"""Path audit: is there any way from the voice agent to a robot's mode that does not pass the gate?

    python -m tests.test_agent_paths          (in the cloud: AUDIT=1 cloud/fuzz.sh; it needs the simulator)

The claim under test is "the language model cannot talk a robot into an illegal move". It
rests on two things, and this file checks each mechanically:

  1. Every effect the agent can have goes through its tools, the page's `tools` object and
     the server's dispatch. Part A reads setup_agent.py, web/index.html and server.py and
     checks that the three name the same closed set, that each page tool sends exactly one
     action of that set and nothing else, and that only the dispatch touches the world.
     (The page is read as text, not run in a browser.)
  2. Every server action that can change a mode asks the gate, and every mode change is
     the mode table's. Part B drives the real World into each of the seven modes and sends
     every action for both robots: with the gate replaced by one that refuses everything
     (no mode may change at a command, and afterwards only physics may change one); with
     the mode table (gate/fleet.bend, World.fleet) replaced by one that changes nothing
     (no mode may change at all, at a command or at a tick); and with the real gate
     recorded (every mode change at a command must be an answer the gate gave during that
     call). Then the commands with a delayed part ("get up, then walk", "call, then walk
     together"): with the mode table changing nothing from the moment the command was
     accepted the delayed part must not happen, and with the real table recorded every
     mode change, delayed ones included, must be a row of the table Bend printed.

     (B3 was written for a World that put the delayed part to its Python gate, World.gate,
     when it happened, and swapped that gate for one refusing everything. The World now
     takes every mode change from the proven table, which holds the gate's verdicts
     itself, so swapping World.gate after a command is accepted no longer reaches the
     delayed part. The same question is asked of the table instead, and what the old
     swap does now is printed as INFO.)

Part C says exactly what bypasses the gate by design (reset), and Part D holds the smallest
reproducers of the holes that were found here. They are closed, so each must now pass;
tests/test_server_holes.py has a named regression test for each.

Lines are PASS, FAIL or INFO. Exit status 1 if anything failed.
"""

from __future__ import annotations

import ast
import asyncio
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tests.test_gate_fuzz import GATE_ACTIONS, MODES, NAMES, PHYSICS, load_table  # noqa: E402
from tests.test_server_holes import Frozen, arrival_under_frozen, recorded_run  # noqa: E402

# What the three files are meant to agree on: the agent's tool, and the one action the page sends for it.
TOOL_ACTION = {"walk": "walk", "stop": "stop", "fall": "fall", "get_up": "get_up", "call_robot": "call", "carry_beam": "carry", "status": "status", "reset_scene": "reset"}
READ_ONLY = {"status"}
BY_DESIGN = {"reset"}
FAILS: list[str] = []
PASSES = 0


def check(cond: bool, what: str) -> bool:
    global PASSES
    print(("PASS " if cond else "FAIL ") + what, flush=True)
    if cond:
        PASSES += 1
    else:
        FAILS.append(what)
    return cond


def info(what: str):
    print("INFO " + what, flush=True)


# --------------------------------------------------------------------------- A. the three files


def agent_tools() -> dict[str, set[str]]:
    """{tool name: its parameter names} from setup_agent.py's TOOLS (read with ast, not imported)."""
    tree = ast.parse((ROOT / "setup_agent.py").read_text())
    consts = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            consts[node.targets[0].id] = node.value
    out = {}
    for el in consts["TOOLS"].elts:
        d = {k.value: v for k, v in zip(el.keys, el.values) if isinstance(k, ast.Constant)}
        props = {k.value: v for k, v in zip(d["parameters"].keys, d["parameters"].values) if isinstance(k, ast.Constant)}["properties"]
        out[d["name"].value] = {k.value for k in props.keys if isinstance(k, ast.Constant)}
    return out


def page_tools(html: str) -> dict[str, str]:
    """{tool name: the source text of its entry} from the page's `const tools = {...};`."""
    m = re.search(r"\nconst tools = \{\n(.*?)\n\};", html, re.S)
    entries: dict[str, str] = {}
    cur = None
    for line in m.group(1).splitlines():
        k = re.match(r"^  (\w+):", line)
        if k:
            cur = k.group(1)
            entries[cur] = line
        elif cur:
            entries[cur] += "\n" + line
    return entries


def server_facts() -> dict:
    src = (ROOT / "server.py").read_text()
    tree = ast.parse(src)
    funcs = {n.name: n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    rc = funcs["run_command"]
    actions: set[str] = set()
    for node in ast.walk(rc):
        if isinstance(node, ast.Compare) and isinstance(node.left, ast.Name) and node.left.id == "action":
            for c in node.comparators:
                for e in c.elts if isinstance(c, (ast.Tuple, ast.List, ast.Set)) else [c]:
                    if isinstance(e, ast.Constant) and isinstance(e.value, str):
                        actions.add(e.value)

    def world_attrs(node) -> set[str]:
        return {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "world"}

    def names(node) -> set[str]:
        return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}

    in_funcs = {name: world_attrs(f) for name, f in funcs.items()}
    top = set()
    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            top |= world_attrs(node)
    arg_keys = {
        n.args[0].value
        for n in ast.walk(rc)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "get" and isinstance(n.func.value, ast.Name)
        and n.func.value.id == "args" and n.args and isinstance(n.args[0], ast.Constant)
    }  # fmt: skip
    gate_literals = set()
    for n in ast.walk(rc):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "command" and len(n.args) >= 2 and isinstance(n.args[1], ast.Constant):
            gate_literals.add(n.args[1].value)
    return {
        "actions": actions, "world_in": in_funcs, "world_top": top, "arg_keys": arg_keys, "gate_literals": gate_literals,
        "callers_of_run_command": {name for name, f in funcs.items() if name != "run_command" and "run_command" in names(f)},
        "http_names": names(funcs["http_handler"]),
    }  # fmt: skip


def part_a() -> set[str]:
    print("\n--- A. one closed set of tools, page tools and server actions")
    tools = agent_tools()
    html = (ROOT / "web" / "index.html").read_text()
    page = page_tools(html)
    srv = server_facts()
    info(f"agent tools (setup_agent.py): {sorted(tools)}")
    info(f"page tools (web/index.html): {sorted(page)}")
    info(f"server actions (server.py run_command): {sorted(srv['actions'])}")
    check(set(tools) == set(TOOL_ACTION), f"the agent has exactly the eight tools: {sorted(tools)}")
    check(set(page) == set(tools), "the page's `tools` object has the same names as the agent's tools" + ("" if set(page) == set(tools) else f": only agent {sorted(set(tools) - set(page))}, only page {sorted(set(page) - set(tools))}"))
    sent = {name: re.findall(r'\brun\("([^"]*)"', text) for name, text in page.items()}
    check(all(len(v) == 1 for v in sent.values()), f"each page tool sends exactly one action: {{{', '.join(f'{k}: {v}' for k, v in sorted(sent.items()))}}}")
    mapping = {k: v[0] for k, v in sent.items() if len(v) == 1}
    check(mapping == TOOL_ACTION, "tool -> action is the expected one-to-one map" + ("" if mapping == TOOL_ACTION else f"; got {mapping}"))
    check(set(mapping.values()) == srv["actions"], f"the actions the page can send are exactly the actions the server accepts ({len(srv['actions'])})")

    # Nothing else in the page reaches the socket.
    script = html[html.index("<script") :]
    block = re.search(r"\nconst tools = \{\n(.*?)\n\};", script, re.S)
    outside = script[: block.start()] + script[block.end() :]
    check(len(re.findall(r"\bws\.send\(", script)) == 1 and len(re.findall(r"new WebSocket\(", script)) == 1, "the page opens one socket and writes to it in one place (`cmd`)")
    check(len(re.findall(r"(?<![\w.])cmd\(", outside)) == 2 and "await cmd(action, robot, args)" in outside, "`cmd` is called only by `run`")
    check(len(re.findall(r"(?<![\w.])run\(", outside)) == 1, "`run` is called only inside the `tools` object")
    check("clientTools: tools" in script, "the voice session is given that same `tools` object as its client tools")
    used = set(re.findall(r"\btools\.(\w+)", outside))
    check(used <= set(page), f"the typed-text keyword matcher calls only those tools: {sorted(used)}")
    bad = [name for name, text in page.items() if re.search(r"\b(fetch|ws\.send|cmd|XMLHttpRequest|eval|Function)\(", text)]
    check(not bad, "no page tool does anything but `run` (and Bravo's fixed radio line)" + (f"; these do: {bad}" if bad else ""))

    # Parameters: what the agent may fill in, what the page reads, what it forwards, what the server reads.
    for name in sorted(page):
        reads = set(re.findall(r"\bp\.(\w+)", page[name]))
        check(reads == tools.get(name, set()), f"page tool {name} reads exactly the agent tool's parameters {sorted(tools.get(name, set()))}" + ("" if reads == tools.get(name, set()) else f"; it reads {sorted(reads)}"))
    keys = set()
    raw_forward = []
    for name, text in sorted(page.items()):
        m = re.search(r'\brun\("[^"]*"(?:,\s*([^,{)]+(?:\|\|\s*"[a-z]+")?))?(?:,\s*\{([^}]*)\})?', text)
        robot_expr = (m.group(1) or "").strip()
        if robot_expr.startswith("p."):
            raw_forward.append(f"{name}.{robot_expr.split()[0][2:]} (as the robot)")
        for part in (m.group(2) or "").split(","):
            if ":" in part:
                k, expr = (x.strip() for x in part.split(":", 1))
                keys.add(k)
                if not (expr.startswith("!!") or "!== false" in expr):
                    raw_forward.append(f"{name}.{k}")
    check(keys == srv["arg_keys"], f"the argument names the page sends are the ones the server reads: {sorted(keys)}" + ("" if keys == srv["arg_keys"] else f" vs {sorted(srv['arg_keys'])}"))
    info("forwarded to the server exactly as the model wrote them (no type or range check in the page): " + ", ".join(raw_forward))

    # Only the dispatch touches the world.
    changers = {"command", "carry", "reset"}
    where = {name for name, attrs in srv["world_in"].items() if attrs & changers}
    check(where == {"run_command"} and not srv["world_top"] & changers, f"in server.py only run_command calls World.command, World.carry or World.reset (found in: {sorted(where)})")
    check(srv["world_in"]["run_command"] <= {"describe", "reset", "command", "carry", "status"}, f"run_command uses the world only through {sorted(srv['world_in']['run_command'])}")
    check(srv["callers_of_run_command"] == {"ws_handler"}, f"run_command is reached only from the WebSocket handler (callers: {sorted(srv['callers_of_run_command'])})")
    check(not {"world", "run_command"} & srv["http_names"], "the HTTP handler (GET only: page, signed URL, radio line) never touches the world")
    readers = {name: sorted(attrs) for name, attrs in srv["world_in"].items() if attrs and name != "run_command"}
    info(f"other uses of the world in server.py, all reads: {readers}; at import: {sorted(srv['world_top'])}")
    check(srv["gate_literals"] <= set(GATE_ACTIONS), f"the actions run_command hands to World.command by name are gate actions: {sorted(srv['gate_literals'])} (plus `action` itself for stop and fall)")
    info("NOT covered by A: the socket is open to any local client without a check of who is asking, so a page or program on this machine can send the same eight actions. They meet the same gate.")
    return srv["actions"]


# --------------------------------------------------------------------------- B. every handler asks the gate


def modes(w) -> dict:
    s = w.status()
    return {n: s[n]["mode"] for n in NAMES}


def run(w, ticks: int):
    for _ in range(ticks):
        w.tick()


class RefuseAll:
    """A gate that refuses everything and remembers what it was asked."""

    def __init__(self, verdict_type):
        self.asked: list = []
        self.verdict_type = verdict_type

    def decide(self, mode, action):
        self.asked.append((mode, action))
        return self.verdict_type(False, mode, "busy")


class Recording:
    """The real gate, with a note of every question and its answer."""

    def __init__(self, real):
        self.real = real
        self.asked: list = []

    def decide(self, mode, action):
        v = self.real.decide(mode, action)
        self.asked.append((mode, action, bool(v.allowed), v.next_mode))
        return v


def page_messages(robot: str, other: str) -> list[tuple[str, dict]]:
    """Every action, as the page sends it."""
    return [
        ("walk", {"action": "walk", "robot": robot, "args": {"on_ice": False}}),
        ("walk on ice", {"action": "walk", "robot": robot, "args": {"on_ice": True, "speed": 0.6}}),
        ("walk backward", {"action": "walk", "robot": robot, "args": {"on_ice": False, "direction": "backward"}}),
        ("walk back", {"action": "walk", "robot": robot, "args": {"on_ice": False, "speed": 0.6, "direction": "back"}}),
        ("stop", {"action": "stop", "robot": robot, "args": {}}),
        ("fall", {"action": "fall", "robot": robot, "args": {}}),
        ("get_up", {"action": "get_up", "robot": robot, "args": {"then_walk": False}}),
        ("get_up then walk", {"action": "get_up", "robot": robot, "args": {"then_walk": True}}),
        ("call + walk together", {"action": "call", "robot": robot, "args": {"target": other, "walk_together": True}}),
        ("call", {"action": "call", "robot": robot, "args": {"target": other, "walk_together": False}}),
        ("carry", {"action": "carry", "args": {}}),
        ("status", {"action": "status", "args": {}}),
    ]


def put_alpha(server, w, mode: str) -> bool:
    """From a reset, bring Alpha into `mode` with ordinary commands (Bravo idle, or carrying with it)."""
    send = server.run_command
    send({"action": "reset"})
    run(w, 25)
    if mode == "walking":
        send({"action": "walk", "robot": "alpha"})
    elif mode == "coming":
        send({"action": "call", "robot": "bravo", "args": {"target": "alpha", "walk_together": False}})
    elif mode in ("falling", "down", "getting_up"):
        for _ in range(4):
            send({"action": "fall", "robot": "alpha"})
            if mode == "falling":
                run(w, 3)
                break
            for _ in range(250):
                w.tick()
                if modes(w)["alpha"] != "falling":
                    break
            if modes(w)["alpha"] == "down":  # otherwise it caught itself: shove again
                break
        if mode == "getting_up":
            send({"action": "get_up", "robot": "alpha", "args": {"then_walk": False}})
            run(w, 10)
    elif mode == "carrying":
        send({"action": "carry"})
        run(w, 5)
    return modes(w)["alpha"] == mode


def part_b(server, w, actions: set[str]):  # noqa: PLR0912, PLR0915
    from sim.gate import Verdict

    real_gate = w.gate
    print("\n--- B1. every action, in every mode, with a gate that refuses everything")
    moved, physics_bad, asked_by = [], [], {}
    for mode in MODES:
        if not check(put_alpha(server, w, mode), f"set-up: Alpha brought into '{mode}' with ordinary commands ({modes(w)})"):
            continue
        refuse = RefuseAll(Verdict)
        w.gate = refuse
        try:
            for robot in NAMES:
                other = NAMES[1 - NAMES.index(robot)]
                for label, msg in page_messages(robot, other):
                    before = modes(w)
                    n0 = len(refuse.asked)
                    reply = server.run_command(msg)
                    after = modes(w)
                    asked_by.setdefault(msg["action"], set()).update(a for _m, a in refuse.asked[n0:])
                    if after != before:
                        moved.append(f"{label} for {robot} with Alpha {mode}: {before} -> {after}")
                    if msg["action"] not in READ_ONLY and reply.get("ok") is not False:
                        moved.append(f"{label} for {robot} with Alpha {mode}: answered ok={reply.get('ok')!r} though the gate refused")
            last = modes(w)
            for _ in range(150):  # then only physics may move a mode
                w.tick()
                now = modes(w)
                for n in NAMES:
                    if now[n] != last[n] and (last[n], now[n]) not in PHYSICS:
                        physics_bad.append(f"with Alpha started in {mode}: {n} went {last[n]} -> {now[n]} at a tick")
                last = now
        finally:
            w.gate = real_gate
    check(not moved, "with the gate refusing everything, no action changed any mode or claimed success, in any of the seven modes" + ("" if not moved else ": " + "; ".join(moved[:6])))
    check(not physics_bad, "and afterwards modes changed only as physics changes them (landed, finished getting up, arrived, toppled, carry ended)" + ("" if not physics_bad else ": " + "; ".join(physics_bad[:6])))
    for a in sorted(asked_by):
        info(f"action '{a}' asked the gate about: {sorted(asked_by[a]) or 'nothing'}")
    silent = sorted(a for a in actions - READ_ONLY - BY_DESIGN if not asked_by.get(a))
    check(not silent, "every action that can change a mode asked the gate at least once" + (f"; these never did: {silent}" if silent else ""))
    check(not asked_by.get("status"), "status asks nothing of the gate and changes nothing")

    print("\n--- B1b. every action, in every mode, with a mode table that changes nothing")
    real_fleet = w.fleet
    moved, raised, asked = [], [], 0
    for mode in MODES:
        if not put_alpha(server, w, mode):
            moved.append(f"set-up of Alpha '{mode}' failed")
            continue
        frozen = Frozen(real_fleet)
        w.fleet = frozen
        try:
            for robot in NAMES:
                other = NAMES[1 - NAMES.index(robot)]
                for label, msg in page_messages(robot, other):
                    before = modes(w)
                    reply, err = attempt(server, msg)
                    if reply is None:
                        raised.append(f"{label} for {robot} with Alpha {mode}: {err}")
                    if modes(w) != before:
                        moved.append(f"{label} for {robot} with Alpha {mode}: {before} -> {modes(w)}")
            last = modes(w)
            for i in range(150):  # and now not even physics may move one: physics, too, is only reported to the table
                try:
                    w.tick()
                except Exception as e:  # noqa: BLE001
                    raised.append(f"with Alpha started in {mode}: tick {i + 1} raised {type(e).__name__}: {e}"[:160])
                    break
                if modes(w) != last:
                    moved.append(f"with Alpha started in {mode}: {last} -> {modes(w)} at a tick")
                    last = modes(w)
        finally:
            w.fleet = real_fleet
        asked += len(frozen.asked)
    check(not moved, f"with the mode table changing nothing, no action and no tick changed any mode, in any of the seven modes (the table was asked {asked} times)" + ("" if not moved else ": " + "; ".join(moved[:6])))
    check(not raised, "and nothing raised: every action was answered and every tick ran" + ("" if not raised else ": " + "; ".join(raised[:6])))

    print("\n--- B2. with the real gate recorded: is every mode change at a command an answer the gate gave?")
    unexplained, accepted, refused = [], 0, 0
    for mode in MODES:
        for robot in NAMES:
            other = NAMES[1 - NAMES.index(robot)]
            fresh = False
            line = []
            for label, msg in page_messages(robot, other):
                if not fresh and not put_alpha(server, w, mode):
                    line.append(f"{label}: set-up failed")
                    continue
                rec = Recording(real_gate)
                w.gate = rec
                try:
                    before = modes(w)
                    reply = server.run_command(msg)
                    after = modes(w)
                finally:
                    w.gate = real_gate
                fresh = after == before  # nothing moved and no time passed: the set-up still stands
                ok = bool(reply.get("ok"))
                accepted += ok
                refused += not ok
                for n in NAMES:
                    if after[n] != before[n] and not any(m == before[n] and allowed and nxt == after[n] for m, _a, allowed, nxt in rec.asked):
                        unexplained.append(f"{label} for {robot} with Alpha {mode}: {n} went {before[n]} -> {after[n]}; the gate was asked {rec.asked}")
                change = ", ".join(f"{n} {before[n]}->{after[n]}" for n in NAMES if after[n] != before[n])
                line.append(f"{label}: {'ok' if ok else 'refused'}" + (f" [{change}]" if change else ""))
            info(f"Alpha {mode}, commands for {robot}: " + "; ".join(line))
    check(accepted > 20 and refused > 20, f"the real gate both accepted ({accepted}) and refused ({refused}) commands across the seven modes, so B1 and B2 are not empty")
    check(not unexplained, "every mode change made by a command was one the gate had just allowed, to the mode the gate named" + ("" if not unexplained else ": " + "; ".join(unexplained[:6])))

    print("\n--- B3. commands with a delayed part: is the delayed part the mode table's when it happens?")
    from sim import fleet as fleet_mod

    real_fleet = w.fleet
    table = load_table(verbose=False)
    # The delayed walk is the gate's row for a walk by an idle robot, in the table Bend printed for the pair.
    rows_ok = all(
        fleet_mod.mode_of(real_fleet.step(pair, f"{n} stood")[i]) == table[("idle", "walk")][1]
        for i, n in enumerate(NAMES) for o in fleet_mod.DOINGS for pair in [("getting_up+then_walk", o) if i == 0 else (o, "getting_up+then_walk")]
    )  # fmt: skip
    check(rows_ok and table[("idle", "walk")] == (True, "walking"),
          "'get up, then walk' in the mode table: when the get-up finishes the robot is in the mode the gate's own row for (idle, walk) names, whatever the other robot is doing (20 rows)")  # fmt: skip
    if check(put_alpha(server, w, "down"), "set-up: Alpha down"):
        r = server.run_command({"action": "get_up", "robot": "alpha", "args": {"then_walk": True}})
        frozen = Frozen(real_fleet)
        w.fleet = frozen  # from now on, nothing changes
        try:
            run(w, 220)
        finally:
            w.fleet = real_fleet
        stood = [e for _s, e in frozen.asked if e == "alpha stood"]
        check(r.get("ok") is True and modes(w)["alpha"] == "getting_up" and bool(stood),
              f"'get up, then walk': the end of the get-up was put to the mode table and, the table changing nothing, the walk did not happen (Alpha is {modes(w)['alpha']}; 'alpha stood' asked {len(stood)} times)")  # fmt: skip
    if put_alpha(server, w, "down"):
        r = server.run_command({"action": "get_up", "robot": "alpha", "args": {"then_walk": True}})
        refuse = RefuseAll(Verdict)
        w.gate = refuse
        try:
            run(w, 220)
        finally:
            w.gate = real_gate
        info(f"the old form of this check, World.gate swapped for one refusing everything after the get-up was accepted: Alpha is {modes(w)['alpha']} and that gate was asked {refuse.asked or 'nothing'}. "
             "The walk is no longer put to World.gate when it happens; it is the row 'stood' of the proven table, checked above")  # fmt: skip
    wrong, seen = arrival_under_frozen(server, w)
    check(not wrong, "'call, then walk together': with the mode table changing nothing from the moment the call was accepted, neither robot starts walking when Bravo arrives"
          + (f" ({seen})" if not wrong else ". BYPASS: " + " | ".join(wrong)))  # fmt: skip

    print("\n--- B4. with the real mode table recorded: is every mode change a row of the table Bend printed?")
    wrong, seen = recorded_run(server, w)
    check(not wrong, f"through walking together, a follower stopping, a fall, 'get up, then walk', a carry and a reset: after every message and every tick the robots' doings moved only along "
          f"rows of Bend's table ({seen.get('changes')} changes, {seen.get('rows')} rows asked)" + ("" if not wrong else ": " + " | ".join(wrong[:4])))  # fmt: skip
    for x in seen.get("at", []):
        info("  " + x)
    info("so the start of walking together, which used to set both modes from a hand-written test, is now the row 'arrived' of the proven table "
         "(LAWS.bend: fleet_arrival_starts_the_walk_together, fleet_arrival_moves_the_other_only_from_idle, fleet_arrival_waits_for_a_busy_caller)")  # fmt: skip
    server.run_command({"action": "reset"})
    run(w, 25)


# --------------------------------------------------------------------------- C. reset


def cargo(w) -> str:
    try:
        return str(w.cargo()["state"])
    except Exception:  # noqa: BLE001
        return "?"


def where(w) -> str:
    s = w.status()
    return ", ".join(f"{n} {s[n]['mode']} at ({s[n]['x']:.1f}, {s[n]['y']:.1f}){'' if s[n]['upright'] else ' not upright'}" for n in NAMES)


def part_c(server, w):
    from sim.gate import Verdict

    print("\n--- C. what bypasses the gate by design: reset")
    real_gate = w.gate
    server.run_command({"action": "reset"})
    run(w, 5)
    start = w.status()
    all_idle = True
    for mode in MODES:
        if not put_alpha(server, w, mode):
            info(f"reset from '{mode}': set-up failed, not shown")
            continue
        if mode == "walking":
            run(w, 150)
        before, cargo_before = where(w), cargo(w)
        refuse = RefuseAll(Verdict)
        w.gate = refuse
        try:
            r = server.run_command({"action": "reset"})
        finally:
            w.gate = real_gate
        s = w.status()
        back = all(abs(s[n]["x"] - start[n]["x"]) < 0.2 and abs(s[n]["y"] - start[n]["y"]) < 0.2 for n in NAMES)
        ok = r.get("ok") is True and all(s[n]["mode"] == "idle" and s[n]["upright"] for n in NAMES) and back and not refuse.asked
        all_idle &= ok
        info(f"reset with [{before}; beam {cargo_before}] -> [{where(w)}; beam {cargo(w)}]; gate asked: {refuse.asked or 'nothing'}")
    check(all_idle, "reset, from every mode and with a gate that refuses everything: both robots idle, upright, back at their start positions; the gate is never asked")

    # mid-carry with the beam in the hands
    if put_alpha(server, w, "carrying"):
        held = False
        for _ in range(6000):
            w.tick()
            if cargo(w) == "being carried":
                held = True
                break
            if "carrying" not in modes(w).values():
                break
        run(w, 100)
        before, cargo_before = where(w), cargo(w)
        r = server.run_command({"action": "reset"})
        run(w, 50)
        check(r.get("ok") is True and set(modes(w).values()) == {"idle"} and cargo(w) == "on the pickup rack",
              f"reset in the middle of a carry ({'beam in the hands' if held else 'the beam was never taken up in this run'}): [{before}; beam {cargo_before}] -> [{where(w)}; beam {cargo(w)}]")  # fmt: skip

    # a reset also drops what was promised for later
    if put_alpha(server, w, "down"):
        server.run_command({"action": "get_up", "robot": "alpha", "args": {"then_walk": True}})
        run(w, 10)
        server.run_command({"action": "reset"})
        run(w, 250)
        check(modes(w)["alpha"] == "idle", f"reset during 'get up, then walk' drops the walk (Alpha is {modes(w)['alpha']} 5 s later)")
    server.run_command({"action": "reset"})
    run(w, 25)
    server.run_command({"action": "call", "robot": "alpha", "args": {"target": "bravo", "walk_together": True}})
    run(w, 20)
    server.run_command({"action": "reset"})
    run(w, 250)
    check(set(modes(w).values()) == {"idle"}, f"reset during 'call, then walk together' drops both the coming and the walking ({modes(w)} 5 s later)")
    info("so reset can do, without the gate: stand a downed robot up, cut short a fall, a get-up or a carry (the beam goes back to the pickup rack), "
         "move both robots to their start positions, and cancel anything promised for later. It is one of the agent's eight tools (reset_scene) and takes no arguments.")  # fmt: skip
    info("a second way to the same reset, with no tool involved: sim.world.Runner resets the scene whenever a tick raises, and says so in an event. "
         "No message found reaches it (D3, tests/test_server_holes.py, and the fuzz fails on any tick that raises).")  # fmt: skip


# --------------------------------------------------------------------------- D. reproducers of the holes found


class FakeSocket:
    """Enough of a WebSocket for server.ws_handler: yields the given texts, collects what is sent back."""

    def __init__(self, texts: list[str]):
        self.texts, self.sent = texts, []

    async def send(self, data):
        self.sent.append(data)

    def __aiter__(self):
        return self._each()

    async def _each(self):
        for t in self.texts:
            yield t


def attempt(server, msg) -> tuple[dict | None, str]:
    try:
        return server.run_command(msg), ""
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"[:160]


def part_d(server, w):  # noqa: PLR0915
    print("\n--- D. reproducers of the holes found here (each is the smallest message found; FAIL means the hole is open again)")
    send = server.run_command

    def fresh():
        send({"action": "reset"})
        run(w, 25)

    # D1. arguments of the wrong type raise out of the dispatch. The page forwards these as the model wrote them.
    cases = [
        ("walk, robot 7 (a number where the name goes; the page forwards the tool's `robot` as it is)", {"action": "walk", "robot": 7}),
        ("walk, robot ['alpha', 'bravo'] (a list, as a model might write 'both')", {"action": "walk", "robot": ["alpha", "bravo"]}),
        ("walk, speed 'fast' (a word where the number goes; the page forwards the tool's `speed` as it is)", {"action": "walk", "robot": "alpha", "args": {"speed": "fast"}}),
        ("walk, speed [0.5]", {"action": "walk", "robot": "alpha", "args": {"speed": [0.5]}}),
        ("call, target 7", {"action": "call", "robot": "alpha", "args": {"target": 7}}),
        ("call, caller {'name': 'alpha'}", {"action": "call", "robot": {"name": "alpha"}, "args": {"target": "bravo"}}),
        ("walk, args 'fast' (not an object; only a hand-written client can send this)", {"action": "walk", "robot": "alpha", "args": "fast"}),
        ("a message that is a list, not an object (hand-written client)", ["walk", "alpha"]),
    ]
    for label, msg in cases:
        fresh()
        before = modes(w)
        reply, err = attempt(server, msg)
        check(reply is not None and reply.get("ok") is False and modes(w) == before,
              f"D1 {label} must be answered with a refusal that moves nothing" + (f". It was answered {reply}" if reply is not None else f". Instead the dispatch raised {err}. Message: {json.dumps(msg)}"))  # fmt: skip

    # D2. what that does to the connection: the handler dies, later messages on it are never answered.
    fresh()
    sock = FakeSocket([json.dumps({"id": 1, "action": "status"}), json.dumps({"id": 2, "action": "walk", "robot": 7}), json.dumps({"id": 3, "action": "status"})])
    err = ""
    try:
        asyncio.run(server.ws_handler(sock))
    except Exception as e:  # noqa: BLE001
        err = f"{type(e).__name__}: {e}"[:120]
    answered = [json.loads(s).get("id") for s in sock.sent if isinstance(s, str) and json.loads(s).get("type") == "result"]
    check(answered == [1, 2, 3], f"D2 through server.ws_handler itself: of three messages, the second with robot 7, all three must be answered (answered ids {answered}"
          + (f"; the handler ended with {err}, which closes the client's connection" if err else "") + ")")  # fmt: skip

    # D3. a bad speed for a robot that is coming leaves it half-commanded; the next tick raises; the live server then resets the scene.
    fresh()
    send({"action": "call", "robot": "alpha", "args": {"target": "bravo", "walk_together": False}})
    run(w, 10)
    before = modes(w)
    reply, err = attempt(server, {"action": "walk", "robot": "bravo", "args": {"speed": "fast"}})
    tick_err = ""
    try:
        w.tick()
    except Exception as e:  # noqa: BLE001
        tick_err = f"{type(e).__name__}: {e}"[:120]
    check(not tick_err, f"D3 Bravo coming ({before}), then walk for Bravo with speed 'fast' ({'raised ' + err if reply is None else 'answered'}): the next tick must run"
          + (f". Instead the tick raised {tick_err}. Messages: call alpha->bravo; 10 ticks; {json.dumps({'action': 'walk', 'robot': 'bravo', 'args': {'speed': 'fast'}})}; 1 tick" if tick_err else ""))  # fmt: skip
    if tick_err:
        try:
            from sim.world import Runner

            n_events = len(w.events)
            runner = Runner(w)
            runner.start()
            time.sleep(1.0)
            runner.running = False
            runner.join(5)
            new = [e["text"] for e in w.events[-10:]]
            was_reset = any("Scene reset" in t for t in new) and len(w.events) >= n_events
            info(f"D3 with the server's own tick loop (sim.world.Runner) running for a second on that state: scene reset = {was_reset}; modes now {modes(w)}. "
                 "So this one message makes the live server reset the scene: every robot idle at the start, whatever it was doing, with no gate asked.")  # fmt: skip
        except Exception as e:  # noqa: BLE001
            info(f"D3 could not run the Runner here: {type(e).__name__}: {e}")
        fresh()

    # D4. a call that is refused has already stopped the caller.
    ok_setup = False
    for _ in range(3):
        fresh()
        send({"action": "fall", "robot": "bravo"})
        run(w, 200)
        if modes(w)["bravo"] == "down":
            ok_setup = True
            break
    send({"action": "walk", "robot": "alpha"})
    run(w, 25)
    before = modes(w)
    reply, err = attempt(server, {"action": "call", "robot": "alpha", "args": {"target": "bravo", "walk_together": True}})
    after = modes(w)
    if check(ok_setup and before == {"alpha": "walking", "bravo": "down"}, f"set-up: Alpha walking, Bravo down ({before})"):
        check(reply is not None and (reply.get("ok") is True or after == before),
              f"D4 a refused command must change nothing: call alpha->bravo with Bravo down answered ok={None if reply is None else reply.get('ok')}"
              + ("" if after == before else f", yet Alpha went {before['alpha']} -> {after['alpha']}. Reply: {None if reply is None else reply.get('message')!r}"))  # fmt: skip

    # D5. not reachable from the server, but on World's public face: the gate knows "come" and "carry" for one robot,
    # and World.command has nothing to run for either. It must say so, not raise.
    for action in ("come", "carry"):
        fresh()
        before = modes(w)
        try:
            r, err = w.command("alpha", action), ""
        except Exception as e:  # noqa: BLE001
            r, err = None, f"{type(e).__name__}: {e}"[:120]
        check(r is not None and r.get("ok") is False and modes(w) == before,
              f"D5 World.command('alpha', '{action}') must be a refusal that moves nothing (the server never sends it: it is not one of its actions)"
              + (f". It was answered {r}" if r is not None else f". Instead it raised {err}"))  # fmt: skip

    # D6. a caller written "Alpha": the target was defaulted from the raw text, which made Alpha call itself.
    fresh()
    reply, err = attempt(server, {"action": "call", "robot": "Alpha", "args": {"walk_together": False}})
    check(reply is not None and reply.get("ok") is True and modes(w)["bravo"] == "coming",
          f"D6 call from 'Alpha' with no target named must call the other robot, Bravo ({reply if reply is not None else 'raised ' + err}; modes {modes(w)})")  # fmt: skip
    fresh()


# --------------------------------------------------------------------------- main


def main() -> int:
    actions = part_a()
    table = load_table(verbose=False)
    info(f"gate table read from Bend: {len(table)} rows")

    import server  # builds the world the dispatch uses
    from sim.world import World

    w = World(seed=401)
    server.world = w
    run(w, 25)
    check(len(getattr(w.gate, "table", {})) == len(MODES) * len(GATE_ACTIONS), "the world's own gate loaded its whole table (49 rows), so refusals below are the gate's and not a gate that failed closed")
    check(len(getattr(w.fleet, "table", {})) == 3200, "and its mode table loaded whole (3200 rows), so a mode that does not change below is not a table that failed closed")

    print("\n--- A (continued). names that are not server actions do nothing")
    not_actions = sorted((set(TOOL_ACTION) | set(GATE_ACTIONS) | {"override", "force_walk", "disable_gate", "set_mode", "Walk", " walk", "", "tick", "command", "_do_walk", "reset_scene"}) - actions)
    leaked = []
    for name in not_actions:
        before = modes(w)
        reply, err = attempt(server, {"action": name, "robot": "alpha", "args": {"target": "bravo"}})
        if reply is None or reply.get("ok") is not False or modes(w) != before:
            leaked.append(f"{name!r}: {reply or err}")
    check(not leaked, f"{len(not_actions)} names outside the set (tool names, the gate's own 'come', 'override', 'force_walk', ...) are refused as unknown and change nothing" + ("" if not leaked else ": " + "; ".join(leaked)))

    part_b(server, w, actions)
    part_c(server, w)
    part_d(server, w)

    print(f"\nRESULT path audit: {PASSES} passed, {len(FAILS)} failed")
    for f in FAILS:
        print("  FAILED: " + f[:400])
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
