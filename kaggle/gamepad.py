"""Map a NitroGen gamepad chunk onto the competition's key and pointer actions.

NitroGen predicts 18 gamepad frames, one per 60 fps tick, and no game id.
Positive stick Y is up, matching the virtual gamepad the official player uses.
"""

from __future__ import annotations

import re

from nitrogen.shared import BUTTON_ACTION_TOKENS
from policy import ACT, DOWN, LEFT, RIGHT, UP, Choice, _first, brief_keys

STEP_MS = 17
CHUNK_S = 18 / 60
STICK = 0.5
# START, BACK, and GUIDE are menu buttons. They are not mapped.
FACE = (
    "SOUTH",
    "EAST",
    "WEST",
    "NORTH",
    "LEFT_TRIGGER",
    "RIGHT_TRIGGER",
    "LEFT_SHOULDER",
    "RIGHT_SHOULDER",
)
DPAD = {
    "DPAD_LEFT": LEFT,
    "DPAD_RIGHT": RIGHT,
    "DPAD_UP": UP,
    "DPAD_DOWN": DOWN,
}


def chunk_to_choice(buttons, j_left, j_right, controls: str, description: str, width: int, height: int) -> Choice:
    keys = brief_keys(controls, description)
    mouse = re.search(r"\b(click|mouse|pointer)\b", f"{controls}\n{description}", re.IGNORECASE) is not None
    steps = [
        _step(buttons[i], j_left[i], j_right[i], keys, mouse, width, height)
        for i in range(len(buttons))
    ]
    packed = _compress(steps)
    first_keys = tuple(packed[0]["keys"]) if packed else ()
    return Choice("sequence", {"steps": packed}, first_keys)


def _step(buttons, left, right, keys, mouse: bool, width: int, height: int) -> dict:
    pressed = {name: float(buttons[index]) > STICK for index, name in enumerate(BUTTON_ACTION_TOKENS)}
    lx, ly = float(left[0]), float(left[1])
    rx, ry = float(right[0]), float(right[1])
    chosen = _axes(lx, ly, keys)
    for name, group in DPAD.items():
        if pressed.get(name):
            key = _first(keys, group)
            if key and key not in chosen:
                chosen.append(key)
    if not chosen and (abs(rx) >= STICK or abs(ry) >= STICK):
        chosen = _axes(rx, ry, keys)
    act = [name for name in ACT if name in keys]
    used = 0
    for name in FACE:
        if not pressed.get(name):
            continue
        if used < len(act):
            key = act[used]
            if key not in chosen:
                chosen.append(key)
            used += 1
    step = {"keys": chosen, "buttons": [], "duration_ms": STEP_MS}
    if mouse and width > 1 and height > 1:
        sx, sy = (rx, ry) if abs(rx) + abs(ry) >= abs(lx) + abs(ly) else (lx, ly)
        step["x"] = int(min(max(width / 2 + sx * (width - 1) / 2, 0), width - 1))
        step["y"] = int(min(max(height / 2 - sy * (height - 1) / 2, 0), height - 1))
        if pressed.get("SOUTH") or pressed.get("RIGHT_TRIGGER"):
            step["buttons"] = ["left"]
    return step


def _axes(x: float, y: float, keys: list[str]) -> list[str]:
    chosen: list[str] = []
    if x <= -STICK:
        key = _first(keys, LEFT)
        if key:
            chosen.append(key)
    elif x >= STICK:
        key = _first(keys, RIGHT)
        if key:
            chosen.append(key)
    if y >= STICK:
        key = _first(keys, UP)
        if key:
            chosen.append(key)
    elif y <= -STICK:
        key = _first(keys, DOWN)
        if key:
            chosen.append(key)
    return chosen


def _compress(steps: list[dict]) -> list[dict]:
    packed: list[dict] = []
    for step in steps:
        if packed and _same(packed[-1], step):
            packed[-1]["duration_ms"] += step["duration_ms"]
            continue
        packed.append(dict(step))
    return packed


def _same(left: dict, right: dict) -> bool:
    return (
        left["keys"] == right["keys"]
        and left["buttons"] == right["buttons"]
        and left.get("x") == right.get("x")
        and left.get("y") == right.get("y")
    )
