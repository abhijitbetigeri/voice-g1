"""Python face of gate/gate.bend.

At startup this runs `bend gate/gate.bend` once, which prints the whole transition
table (7 modes x 7 actions) computed by the proven Bend function, and keeps it.
Every spoken command is then a dictionary lookup.

Fails closed: if bend is missing, the output is malformed, or a (mode, action) pair
is not in the table, the command is refused.
"""

from __future__ import annotations

import dataclasses
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODES = ("idle", "walking", "coming", "falling", "down", "getting_up", "carrying")
ACTIONS = ("walk", "stop", "fall", "get_up", "carry", "call", "come")
HINTS = {
    "on_the_ground": "It's on the ground. Ask it to get up first.",
    "already_standing": "It's already on its feet.",
    "busy": "It's in the middle of something and can't be interrupted.",
    "gate_unavailable": "The command gate is not loaded.",
}
LINE = re.compile(r"^(\w+) (\w+) -> (allowed|refused) (\w+)$")


@dataclasses.dataclass(frozen=True)
class Verdict:
    allowed: bool
    next_mode: str
    reason: str = ""

    @property
    def hint(self) -> str:
        return HINTS.get(self.reason, "")


def _bend() -> str | None:
    return shutil.which("bend") or next((str(p) for p in [Path.home() / ".bend/bin/bend"] if p.exists()), None)


def load_table() -> dict[tuple[str, str], Verdict]:
    exe = _bend()
    if exe is None:
        return {}
    env = dict(os.environ, BEND_NO_TELEMETRY="1")
    try:
        r = subprocess.run([exe, str(ROOT / "gate" / "gate.bend")], capture_output=True, text=True, timeout=30, env=env)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    if r.returncode != 0:
        return {}
    table = {}
    for line in r.stdout.splitlines():
        m = LINE.match(line.strip())
        if not m:
            continue
        mode, action, kind, val = m.groups()
        if mode not in MODES or action not in ACTIONS:
            return {}
        if kind == "allowed":
            if val not in MODES:
                return {}
            table[(mode, action)] = Verdict(True, val)
        else:
            table[(mode, action)] = Verdict(False, mode, val)
    return table if len(table) == len(MODES) * len(ACTIONS) else {}


class Gate:
    def __init__(self):
        self.table = load_table()
        if not self.table:
            print("WARNING: Bend gate table did not load; every command will be refused.", flush=True)

    def decide(self, mode: str, action: str) -> Verdict:
        v = self.table.get((mode, action))
        return v if v is not None else Verdict(False, mode, "gate_unavailable")


if __name__ == "__main__":
    g = Gate()
    for m in MODES:
        for a in ACTIONS:
            v = g.decide(m, a)
            print(f"{m} {a} -> {'allowed ' + v.next_mode if v.allowed else 'refused ' + v.reason}")
