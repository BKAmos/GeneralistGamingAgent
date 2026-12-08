"""Load the public NitroGen checkpoint from disk and turn one frame into a sequence.

Internet stays off. The 1.9 GB ng.pt file is not in this repo. Attach it on
Kaggle, or set NITROGEN_CKPT. The vision tower is built from the vendored
SigLIP2 config so startup does not download weights.

The scored machine is the competition GPU. The same 493M checkpoint fits a
12 GB card, so nothing here is a smaller 3060 variant. A machine without CUDA
keeps the brief-and-pixel policy unless NITROGEN_ALLOW_CPU=1.
"""

from __future__ import annotations

import io
import os
from pathlib import Path

from gamepad import CHUNK_S, chunk_to_choice
from policy import Choice, Memory, fit_tools

_HERE = Path(__file__).resolve().parent


class Player:
    def __init__(self, session) -> None:
        self.session = session

    def choose(self, obs, memory: Memory, tools) -> Choice:
        info = obs.info if isinstance(getattr(obs, "info", None), dict) else {}
        elapsed = float(obs.elapsed_s)
        new_game = memory.elapsed_s is not None and elapsed + 0.05 < memory.elapsed_s
        if new_game:
            memory.hold_until = None
            memory.holding = None
            self.session.reset()
        elif memory.hold_until is not None and elapsed < memory.hold_until:
            memory.elapsed_s = elapsed
            return Choice("skip")

        from PIL import Image

        frame = Image.open(io.BytesIO(obs.image)).convert("RGB")
        pred = self.session.predict(frame)
        choice = chunk_to_choice(
            pred["buttons"],
            pred["j_left"],
            pred["j_right"],
            str(info.get("controls") or ""),
            str(info.get("description") or ""),
            int(info.get("width") or frame.size[0]),
            int(info.get("height") or frame.size[1]),
        )
        memory.elapsed_s = elapsed
        memory.hold_until = elapsed + CHUNK_S
        memory.holding = choice.keys
        return fit_tools(choice, tools)


def load_player():
    checkpoint = find_checkpoint()
    if checkpoint is None:
        return None
    import torch

    if not torch.cuda.is_available() and os.environ.get("NITROGEN_ALLOW_CPU") != "1":
        return None
    _install_offline_vision()
    from nitrogen.inference_session import InferenceSession, load_model

    model, tokenizer, _processor, ckpt_config, game_mapping, ratio = load_model(str(checkpoint))
    session = InferenceSession(
        model,
        str(checkpoint),
        tokenizer,
        _Processor(),
        ckpt_config,
        game_mapping,
        None,
        False,
        1.0,
        ratio,
        context_length=1,
    )
    return Player(session)


def find_checkpoint() -> Path | None:
    named = os.environ.get("NITROGEN_CKPT")
    if named and Path(named).is_file():
        return Path(named)
    roots = [Path("/kaggle/input"), _HERE]
    for root in roots:
        if not root.exists():
            continue
        match = next(root.rglob("ng.pt"), None)
        if match is not None:
            return match
    return None


def _install_offline_vision() -> None:
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    from transformers import AutoImageProcessor, SiglipVisionConfig, SiglipVisionModel

    vision_config = SiglipVisionConfig.from_json_file(_HERE / "siglip2_vision_config.json")

    def offline(cls, _name, *args, **kwargs):
        raw = cls(vision_config)
        if hasattr(raw, "vision_model"):
            return raw

        class _Wrap:
            vision_model = raw

        return _Wrap()

    SiglipVisionModel.from_pretrained = classmethod(offline)
    AutoImageProcessor.from_pretrained = staticmethod(lambda *args, **kwargs: _Processor())


class _Processor:
    def __call__(self, images, return_tensors="pt"):
        import torch

        image = images[0].convert("RGB").resize((256, 256))
        pixels = torch.tensor(list(image.getdata()), dtype=torch.float32).reshape(256, 256, 3)
        pixels = (pixels / 255.0 - 0.5) / 0.5
        return {"pixel_values": pixels.permute(2, 0, 1).unsqueeze(0)}
