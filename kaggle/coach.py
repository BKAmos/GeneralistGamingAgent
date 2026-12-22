"""Gemma coach behind a fast actor.

The actor answers every decision immediately. Gemma 4 31B looks at the latest
frame on a background thread and leaves one action. Fresh advice becomes a
hold with duration_ms 0. Decisions return skip only while that hold is still
current. The next fresh reply replaces the hold. Advice older than four
seconds, or from the previous game, is dropped and the brief-and-pixel actor
acts again. The model is the public W4A16 checkpoint. Weights are not stored
in this repository.
"""

from __future__ import annotations

import io
import json
import os
import threading
from pathlib import Path

from policy import Choice, fit_tools

STALE_S = 4.0
MIN_GPU_BYTES = 40 * 1024**3
START = '{"tool":"'

RULES = """You play a real-time game from one screenshot. The game keeps running while you decide.
Reply with one JSON action and nothing else:
{"tool":"sequence","params":{"steps":[{"keys":["ArrowRight"],"buttons":[],"duration_ms":0}]}}
{"tool":"press_key","params":{"key":"Space"}}
{"tool":"click","params":{"x":500,"y":500}}
{"tool":"skip"}
A sequence step with duration_ms 0 holds those keys until the next action.
Coordinates are on a 0-999 grid: x from the left edge, y from the top edge.
Use only keys named in the brief. If a menu is showing, start the game the way the brief says.
"""


class Coach:
    def __init__(self, generate) -> None:
        self.generate = generate
        self.lock = threading.Lock()
        self.job = None
        self.advice = None
        self.generation = 0
        self.holding = False
        self.held_elapsed = None
        self.held_generation = None
        self.last_elapsed = None
        self.wake = threading.Event()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def choose(self, obs, tools) -> Choice | None:
        elapsed = float(obs.elapsed_s)
        info = obs.info if isinstance(getattr(obs, "info", None), dict) else {}
        with self.lock:
            if self.last_elapsed is not None and elapsed + 0.05 < self.last_elapsed:
                self.generation += 1
                self.advice = None
                self.holding = False
                self.held_elapsed = None
                self.held_generation = None
                self.job = None
            self.last_elapsed = elapsed
            self.job = {
                "image": obs.image,
                "controls": str(info.get("controls") or ""),
                "description": str(info.get("description") or ""),
                "width": int(info.get("width") or 0),
                "height": int(info.get("height") or 0),
                "elapsed": elapsed,
                "generation": self.generation,
            }
            advice = self.advice
            self.advice = None
            holding = self.holding
            held_elapsed = self.held_elapsed
            held_generation = self.held_generation
        self.wake.set()

        if advice is not None and advice["generation"] == self.generation:
            if elapsed - advice["elapsed"] <= STALE_S:
                held = as_held_action(advice["choice"])
                with self.lock:
                    self.holding = True
                    self.held_elapsed = advice["elapsed"]
                    self.held_generation = advice["generation"]
                return fit_tools(held, tools)

        if (
            holding
            and held_generation == self.generation
            and held_elapsed is not None
            and elapsed - held_elapsed <= STALE_S
        ):
            return Choice("skip")

        if holding:
            with self.lock:
                if self.held_elapsed == held_elapsed and self.held_generation == held_generation:
                    self.holding = False
                    self.held_elapsed = None
                    self.held_generation = None
        return None

    def _loop(self) -> None:
        while True:
            self.wake.wait()
            self.wake.clear()
            with self.lock:
                job = self.job
                self.job = None
            if job is None:
                continue
            try:
                choice = self._think(job)
            except Exception:
                choice = None
            if choice is None or choice.tool == "skip":
                continue
            with self.lock:
                if job["generation"] != self.generation:
                    continue
                self.advice = {
                    "choice": choice,
                    "elapsed": job["elapsed"],
                    "generation": job["generation"],
                }

    def _think(self, job) -> Choice | None:
        text = self.generate(job)
        return parse_reply(text, job["width"], job["height"])


def as_held_action(choice: Choice) -> Choice:
    # Key actions hold until the next non-skip reply. A click or move stays
    # that tool so the harness still clicks.
    if choice.tool in {"click", "move"}:
        return choice
    step = {"keys": [], "buttons": [], "duration_ms": 0}
    params = choice.params or {}
    if choice.tool == "sequence":
        steps = params.get("steps") or []
        if steps and isinstance(steps[0], dict):
            first = steps[0]
            step["keys"] = list(first.get("keys") or [])
            step["buttons"] = list(first.get("buttons") or [])
            if "x" in first:
                step["x"] = first["x"]
            if "y" in first:
                step["y"] = first["y"]
    elif choice.tool == "press_key" and params.get("key"):
        step["keys"] = [str(params["key"])]
    elif choice.tool == "wait":
        return choice
    keys = tuple(step["keys"])
    return Choice("sequence", {"steps": [step]}, keys)


def parse_reply(text: str, width: int, height: int) -> Choice | None:
    start = text.find("{")
    if start < 0:
        return None
    try:
        payload, _end = json.JSONDecoder().raw_decode(text[start:])
    except json.JSONDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    tool = payload.get("tool")
    if tool == "skip":
        return Choice("skip")
    params = payload.get("params")
    if tool not in {"click", "move", "press_key", "sequence", "wait"} or not isinstance(params, dict):
        return None
    params = _to_pixels(params, width, height)
    if tool == "move":
        step = {"keys": [], "buttons": [], "duration_ms": 0}
        if "x" in params and "y" in params:
            step["x"] = params["x"]
            step["y"] = params["y"]
        return Choice("sequence", {"steps": [step]})
    keys = ()
    if tool == "sequence":
        steps = params.get("steps") or []
        if steps and isinstance(steps[0], dict):
            keys = tuple(steps[0].get("keys") or ())
    elif tool == "press_key" and params.get("key"):
        keys = (str(params["key"]),)
    return Choice(tool, params, keys)


def _to_pixels(params: dict, width: int, height: int) -> dict:
    scaled = dict(params)
    steps = []
    for step in scaled.get("steps") or []:
        steps.append(_point(dict(step), width, height))
    if steps:
        scaled["steps"] = steps
    return _point(scaled, width, height)


def _point(target: dict, width: int, height: int) -> dict:
    if "x" in target and width > 1:
        target["x"] = _axis(target["x"], width)
    if "y" in target and height > 1:
        target["y"] = _axis(target["y"], height)
    return target


def _axis(value, size: int) -> int:
    number = int(value)
    if 0 <= number <= 999:
        number = number * (size - 1) // 999
    return min(max(number, 0), size - 1)


def load_coach():
    try:
        weights = find_weights()
        if weights is None:
            return None
        import torch

        if not torch.cuda.is_available():
            return None
        if torch.cuda.get_device_properties(0).total_memory < MIN_GPU_BYTES:
            return None
        generate = _load_gemma(weights)
        return Coach(generate)
    except Exception:
        return None


def find_weights() -> Path | None:
    named = os.environ.get("GEMMA_WEIGHTS")
    if named and (Path(named) / "config.json").is_file():
        return Path(named)
    root = Path("/kaggle/input")
    if not root.exists():
        return None
    for path in root.rglob("model.safetensors"):
        text = str(path).lower()
        if "gemma-4-31b" in text and "w4a16" in text:
            return path.parent
    return None


def _load_gemma(weights: Path):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    import torch
    from PIL import Image
    from transformers import AutoConfig, AutoModelForImageTextToText, AutoProcessor

    processor = AutoProcessor.from_pretrained(weights, local_files_only=True)
    config = AutoConfig.from_pretrained(weights, local_files_only=True)
    quantization = getattr(config, "quantization_config", None)
    if isinstance(quantization, dict):
        quantization["dequantize"] = True
    elif quantization is not None:
        quantization.dequantize = True
    model = AutoModelForImageTextToText.from_pretrained(
        weights,
        config=config,
        dtype=torch.bfloat16,
        device_map="cuda",
        local_files_only=True,
    )
    try:
        from compressed_tensors.offload import remove_dispatch

        remove_dispatch(model)
    except Exception:
        pass
    model.eval()

    def generate(job) -> str:
        frame = Image.open(io.BytesIO(job["image"])).convert("RGB")
        frame.thumbnail((768, 768))
        brief = (
            f"Brief: {job['description']}\nControls: {job['controls']}\n"
            "Reply with one JSON action."
        )
        messages = [
            {"role": "system", "content": [{"type": "text", "text": RULES}]},
            {"role": "user", "content": [{"type": "image"}, {"type": "text", "text": brief}]},
        ]
        try:
            prompt = processor.apply_chat_template(
                messages, add_generation_prompt=True, enable_thinking=False
            )
        except TypeError:
            prompt = processor.apply_chat_template(messages, add_generation_prompt=True)
        prompt = prompt + START
        inputs = processor(text=prompt, images=[frame], return_tensors="pt").to(model.device)
        with torch.inference_mode():
            try:
                reply = model.generate(
                    **inputs,
                    max_new_tokens=80,
                    do_sample=False,
                    prompt_lookup_num_tokens=20,
                )
            except TypeError:
                reply = model.generate(**inputs, max_new_tokens=80, do_sample=False)
        tail = processor.decode(reply[0, inputs["input_ids"].shape[1] :], skip_special_tokens=True)
        return START + tail

    return generate
