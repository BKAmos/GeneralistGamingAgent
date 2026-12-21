"""Scored entry. One Agent plays every official game from the brief and the screen.

Kaggle loads this file from /kaggle/working/agent.py. gga.protocol is provided
by the attached competition dataset at runtime.
"""

from __future__ import annotations

import io
import sys
import threading
from pathlib import Path

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from policy import Choice, Memory, decide, fit_tools

_SMALL = (32, 24)


class Agent:
    def __init__(self) -> None:
        self.memory = Memory()
        self.coach = None
        self._coach_owned = False
        self._coach_lock = threading.Lock()
        # The server constructs Agent before it listens. A slow or hung Gemma
        # load must not hold that up. Decisions use the pixel policy until the
        # coach is ready, and stay on it if the load fails.
        loader = threading.Thread(target=self._load_coach, daemon=True)
        loader.start()

    def _load_coach(self) -> None:
        coach = None
        try:
            from coach import load_coach

            coach = load_coach()
        except Exception:
            coach = None
        with self._coach_lock:
            self.coach = coach

    def step(self, obs, tools):
        choice = self._choice(obs, tools)
        from gga.protocol import Action

        if choice.params is None:
            return Action(choice.tool)
        return Action(choice.tool, choice.params)

    def _choice(self, obs, tools):
        with self._coach_lock:
            coach = self.coach
        if coach is not None:
            try:
                choice = coach.choose(obs, tools)
            except Exception:
                choice = None
                with self._coach_lock:
                    if self.coach is coach:
                        self.coach = None
            # skip means a committed coach program is still running, so the
            # pixel actor yields. None means the actor should decide.
            if choice is not None:
                # The coach now owns the keys. Drop the actor hold so that
                # when the timed program ends, the actor re-issues its keys
                # instead of skipping because holding still matches.
                self.memory.holding = None
                self._coach_owned = True
                return choice
            if self._coach_owned:
                self.memory.holding = None
                self._coach_owned = False
        return plan(obs, self.memory, tools)


def plan(obs, memory: Memory, tools=None) -> Choice:
    try:
        info = obs.info if isinstance(getattr(obs, "info", None), dict) else {}
        elapsed_s = float(obs.elapsed_s)
        if memory.elapsed_s is not None and elapsed_s + 0.05 < memory.elapsed_s:
            memory.prev_small = None
        salient = salient_point(getattr(obs, "image", None), memory)
        choice = decide(
            controls=str(info.get("controls") or ""),
            description=str(info.get("description") or ""),
            width=int(info.get("width") or 0),
            height=int(info.get("height") or 0),
            elapsed_s=float(obs.elapsed_s),
            salient=salient,
            memory=memory,
        )
        return fit_tools(choice, tools)
    except Exception:
        return Choice("skip")


def salient_point(image, memory: Memory):
    if not image:
        return None
    try:
        from PIL import Image
    except ImportError:
        return None
    source = Image.open(io.BytesIO(image)).convert("L")
    full_w, full_h = source.size
    frame = source.resize(_SMALL)
    pixels = list(frame.getdata())
    previous = memory.prev_small
    memory.prev_small = pixels
    if previous and len(previous) == len(pixels):
        weights = [abs(a - b) for a, b in zip(pixels, previous)]
    else:
        mean = sum(pixels) / len(pixels)
        weights = [abs(p - mean) for p in pixels]
    total = sum(weights)
    if total <= 0:
        return None
    width, height = _SMALL
    sx = sy = 0
    for index, weight in enumerate(weights):
        sx += (index % width) * weight
        sy += (index // width) * weight
    # JPEG pixels are the action coordinates. Map the coarse centroid back.
    return (sx / total + 0.5) * (full_w / width), (sy / total + 0.5) * (full_h / height)
