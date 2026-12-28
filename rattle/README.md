# The proofs in Rattle

The 172 laws of [`LAWS.bend`](../LAWS.bend) and the geometry of [`lean/`](../lean), ported to [Rattle](https://github.com/anthropics/rattle) and its proof language AnTT, and proved there. The simulator does not run this code: it loads the tables that Bend prints, and the tables printed here are byte for byte the same.

| Original | Port | Count |
|---|---|---|
| `gate/gate.bend`: which commands are allowed | `gate/` | 15 laws |
| `carry/steps.bend`: the steps of the lift and carry, and the monitor | `steps/` | 115 laws |
| `gate/fleet.bend`: what the two robots are doing | `fleet/` | 42 laws |
| `lean/CarryProofs`: the geometry | `geometry/` | 93 theorems |

A law is a named `ensures` clause on the function it is about, under its name in `LAWS.bend`. In [`gate/src/lib.rt`](gate/src/lib.rt):

```
ensures down_never_walks { mode ≡ types.Down → action ≡ types.Walk → result ≡ types.Refused types.OnTheGround }
```

`geometry/` also has 18 theorems and 52 constant checks that tie the exact fractions the code computes with to the real numbers the theorems are about, and `Match.antt`, which runs the definitions on 390 inputs and compares them with `sim/carry_math.py`.

## Run it

It needs Linux on x86-64 with AVX2, Python 3.11 or newer, and Rattle 0.1.0-preview.3, a community build:

```sh
curl -fsSL https://rattlefoundation.org/install.sh | sh -s -- --version v0.1.0-preview.3
. ~/.rattle/env
rattle/check.sh
```

`check.sh` proves the laws and the geometry, confirms that the generated files are what their generators write, and prints the decision tables. With Bend installed it also compares the tables. On a cloud machine: see the top of [`cloud/rattle_check.sh`](../cloud/rattle_check.sh). One crate alone: `cd rattle/gate && cargo-rattle prove`.

## What is not shown

- The simulator, the walking policy, the speech recognition and the language model are not covered, and neither are the measurements the rules are given.
- The proofs are about the Rattle source. The compiled program was not checked against them, and printing the tables is under no contract.
- The geometry is about a mathematical model. It rests on one axiom, excluded middle (`Prim.Axiom.lem`).
- The Rattle build is an unaudited preview.

## Can the proofs fail?

- **Laws.** 190 deliberate changes: wrong function bodies, and every threshold one unit up and one unit down. 189 are rejected, and each of the 172 laws is tripped at least once. The one accepted is `NO_LIMIT` lowered by 1: it stands for "no limit" and is the largest number a reading can hold, so nothing depends on the difference.
- **Geometry.** 36 deliberate changes, all rejected.
- Seven laws of `LAWS.bend`, `raw_..._ends_at_its_limit`, exist because of this. Before them, seven time limits could be moved one tick later and no law objected.

## Next to Bend and Lean

**The command gate**, written in all three languages, with every single-entry mistake (146) tried in each:

| | Bend | Lean | Rattle |
|---|---|---|---|
| Mistakes that break a law, rejected | 134 of 134 | 134 of 134 | 134 of 134 |
| Mistakes that break no law, rejected anyway | 7 of 12 | 0 of 12 | 0 of 12 |

Bend's 7 come from four proofs that name the refusal reason, which no law asks for. `compare/bend-robust/` has those proofs rewritten.

**The geometry**, with 35 of the 36 changes made in the Lean files as well (the other redefines the absolute value, which Lean takes from Mathlib):

| | Lean 4.36.0 | Rattle 0.1.0-preview.3 |
|---|---|---|
| Mistakes rejected | 35 of 35 | 35 of 35 |
| Check from scratch, median of 5 | 65.5 s, Mathlib prebuilt | 3.1 s, its library included |
| Nothing changed | 6.9 s | 0.11 s |
| A comment added to `LoadSharing` | 21.3 s | 0.19 s |

Each was timed alone, with 8 threads, on a cloud machine with the same kind of processor (AMD EPYC 7R13). The times compare these two projects, not the languages: every Lean file here loads all of Mathlib, and the two do not hold exactly the same files. On the small gate Lean is the faster one, 0.38 s against 4.8 s.

The statements: `compare/statements.py` finds 76 of the 93 identical to the Lean ones after respelling, and prints the other 17, which were read by hand and differ in notation only.

## Files

| Path | What |
|---|---|
| `check.sh` | checks everything |
| `gate/`, `steps/`, `fleet/` | the laws |
| `tables/` | prints the decision tables |
| `geometry/` | the theorems |
| `gen/` | writes the repetitive files; edit these and the templates, not their output |
| `breaks/` | the deliberate changes: scripts and results |
| `compare/` | the gate in three languages, the statement comparison, the timings |
