"""Brief-and-pixels policy for the Generalist Gaming Agent submission.

The brief is part of every observation. This module does not name games and
does not keep a per-game script.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

LEFT = ("ArrowLeft", "a")
RIGHT = ("ArrowRight", "d")
UP = ("ArrowUp", "w")
DOWN = ("ArrowDown", "s")
ACT = ("Space", "Enter", "z", "j", "k", "x")

_PATTERNS: tuple[tuple[str, str], ...] = (
    ("ArrowLeft", r"arrow\s*left|arrowleft|left arrow"),
    ("ArrowRight", r"arrow\s*right|arrowright|right arrow"),
    ("ArrowUp", r"arrow\s*up|arrowup|up arrow"),
    ("ArrowDown", r"arrow\s*down|arrowdown|down arrow"),
    ("Space", r"\bspace(?:bar)?\b"),
    ("Enter", r"\b(?:enter|return)\b"),
    ("Shift", r"\bshift\b"),
    ("Tab", r"\btab\b"),
    ("w", r"\bw\b"),
    ("a", r"\ba\b"),
    ("s", r"\bs\b"),
    ("d", r"\bd\b"),
    ("z", r"\bz\b"),
    ("j", r"\bj\b"),
    ("k", r"\bk\b"),
    ("x", r"\bx\b"),
)


@dataclass
class Memory:
    elapsed_s: float | None = None
    holding: tuple[str, ...] | None = None
    started: bool = False
    prev_small: list[int] | None = None
    hold_until: float | None = None


@dataclass
class Choice:
    tool: str
    params: dict | None = None
    keys: tuple[str, ...] = field(default_factory=tuple)


def brief_keys(controls: str, description: str) -> list[str]:
    text = f"{controls}\n{description}"
    found: list[str] = []
    if re.search(r"\barrows?\b", text, re.IGNORECASE):
        found.extend(["ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown"])
    if re.search(r"\bwasd\b", text, re.IGNORECASE):
        found.extend(["w", "a", "s", "d"])
    for name, pattern in _PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            found.append(name)
    ordered: list[str] = []
    for name in found:
        if name not in ordered:
            ordered.append(name)
    return ordered


def _first(keys: list[str], options: tuple[str, ...]) -> str | None:
    for name in options:
        if name in keys:
            return name
    return None


def _mouse_only(controls: str, description: str, keys: list[str]) -> bool:
    text = f"{controls}\n{description}"
    mentions_mouse = re.search(r"\b(click|mouse|pointer)\b", text, re.IGNORECASE) is not None
    movement = any(_first(keys, group) for group in (LEFT, RIGHT, UP, DOWN))
    return mentions_mouse and not movement and not _first(keys, ACT)


def _start_action(controls: str, description: str, width: int, height: int) -> Choice | None:
    text = f"{controls}\n{description}"
    if re.search(r"click to (start|play|begin)", text, re.IGNORECASE):
        return Choice("click", {"x": max(width - 1, 0) // 2, "y": max(height - 1, 0) // 2})
    match = re.search(
        r"(?:press|hit).{0,16}\b(enter|return|space|spacebar)\b.{0,24}\b(start|play|begin)\b",
        text,
        re.IGNORECASE,
    )
    if not match:
        return None
    key = "Space" if match.group(1).lower().startswith("space") else "Enter"
    return Choice("press_key", {"key": key})


def _steer(keys: list[str], salient: tuple[float, float] | None, width: int, height: int, elapsed_s: float) -> tuple[str, ...]:
    if salient is None or width <= 1 or height <= 1:
        options = [_first(keys, group) for group in (LEFT, RIGHT, UP, DOWN, ACT)]
        options = [name for name in options if name]
        if not options:
            return ()
        return (options[int(elapsed_s // 1.5) % len(options)],)

    cx, cy = salient
    chosen: list[str] = []
    if cx < width * 0.42:
        key = _first(keys, LEFT)
        if key:
            chosen.append(key)
    elif cx > width * 0.58:
        key = _first(keys, RIGHT)
        if key:
            chosen.append(key)
    if cy < height * 0.42:
        key = _first(keys, UP)
        if key:
            chosen.append(key)
    elif cy > height * 0.58:
        key = _first(keys, DOWN)
        if key:
            chosen.append(key)
    aligned = abs(cx - width / 2) < width * 0.12 and abs(cy - height / 2) < height * 0.12
    act = _first(keys, ACT)
    if act and (aligned or not chosen):
        chosen.append(act)
    if not chosen and act:
        chosen.append(act)
    return tuple(chosen)


def _sequence(keys: tuple[str, ...], salient: tuple[float, float] | None, width: int, height: int) -> dict:
    step: dict = {"keys": list(keys), "buttons": [], "duration_ms": 0}
    if salient is not None and width > 1 and height > 1:
        step["x"] = int(min(max(salient[0], 0), width - 1))
        step["y"] = int(min(max(salient[1], 0), height - 1))
    return {"steps": [step]}


def decide(
    controls: str,
    description: str,
    width: int,
    height: int,
    elapsed_s: float,
    salient: tuple[float, float] | None,
    memory: Memory,
) -> Choice:
    if memory.elapsed_s is not None and elapsed_s + 0.05 < memory.elapsed_s:
        memory.holding = None
        memory.started = False
        memory.hold_until = None
    memory.elapsed_s = elapsed_s

    if not memory.started and elapsed_s < 2:
        opening = _start_action(controls, description, width, height)
        if opening is not None:
            memory.started = True
            memory.holding = None
            return opening
    memory.started = True

    keys = brief_keys(controls, description)
    if _mouse_only(controls, description, keys):
        if salient is None:
            x, y = max(width - 1, 0) // 2, max(height - 1, 0) // 2
        else:
            x = int(min(max(salient[0], 0), max(width - 1, 0)))
            y = int(min(max(salient[1], 0), max(height - 1, 0)))
        click = ("click", x, y)
        if memory.holding == click:
            return Choice("skip")
        memory.holding = click
        return Choice("click", {"x": x, "y": y})

    chosen = _steer(keys, salient, width, height, elapsed_s)
    if not chosen:
        return Choice("skip")
    if memory.holding == chosen:
        return Choice("skip")
    memory.holding = chosen
    return Choice("sequence", _sequence(chosen, salient, width, height), chosen)


def tool_names(tools) -> list[str]:
    names: list[str] = []
    for tool in tools or []:
        if isinstance(tool, str):
            names.append(tool)
        elif isinstance(tool, dict):
            name = tool.get("name") or tool.get("tool")
            if name:
                names.append(str(name))
        else:
            name = getattr(tool, "name", None)
            if name:
                names.append(str(name))
    return names


def fit_tools(choice: Choice, tools) -> Choice:
    names = tool_names(tools)
    if not names or choice.tool in names or choice.tool == "skip":
        return choice
    if choice.tool == "sequence" and "press_key" in names and choice.keys:
        return Choice("press_key", {"key": choice.keys[0]}, choice.keys)
    if "skip" in names:
        return Choice("skip")
    return choice
