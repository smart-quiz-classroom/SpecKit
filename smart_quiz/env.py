"""Load local settings from an untracked .env file in the project root.

Only simple KEY=VALUE lines are supported (blank lines and # comments are
ignored, surrounding quotes are stripped). Variables already set in the real
environment always win, so a terminal setting overrides the file. The .env
file is git-ignored and must never be committed.
"""
from __future__ import annotations

import os
from pathlib import Path


def parse_env(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):]
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def load_env_file(path: Path) -> None:
    if not path.is_file():
        return
    for key, value in parse_env(path.read_text(encoding="utf-8-sig")).items():
        # Empty values in the file do not mask a missing variable.
        if value:
            os.environ.setdefault(key, value)
