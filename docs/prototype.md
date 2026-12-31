# Pilot experiment · chronological DPLL

The baseline scans every clause until unit propagation reaches a fixed point.
An explicit trail records assignments. The first unresolved clause supplies its
last free literal as a decision. A stack stores the trail length and the first
polarity for each untried alternative. A conflict unwinds to the latest such
mark, then tries the opposite sign. Once this stack is empty, a conflict proves
that the search tree is exhausted. There is no learning or preprocessing beyond
input normalization. The baseline produces no UNSAT trace.

## Reproduce

Run `make` and `python3 bench/prototype.py` from the repository root.
The Python driver takes five end-to-end wall times per problem, including
subprocess launch, standard input, output and model checking inside the solver.
The table shows medians from one run on a shared Linux x86-64 machine (AMD EPYC
9V74, GCC 14.2, -O3 -DNDEBUG, Python 3.12). Millisecond-scale observations are
sensitive to process startup. These numbers serve as a pilot only.

| Problem | Answer | Variables | Clauses | Decisions | Conflicts | Median ms |
|---|:---:|---:|---:|---:|---:|---:|
| Queens 4 | SAT | 16 | 80 | 5 | 2 | 4.638 |
| Queens 8 | SAT | 64 | 736 | 50 | 24 | 3.644 |
| Queens 12 | SAT | 144 | 2,608 | 113 | 54 | 5.814 |
| Pigeons 6 into 5 | UNSAT | 30 | 141 | 238 | 120 | 3.539 |
| Pigeons 7 into 6 | UNSAT | 42 | 238 | 1,438 | 720 | 5.597 |
| Pigeons 8 into 7 | UNSAT | 56 | 372 | 10,078 | 5,040 | 24.264 |
| Pigeons 9 into 8 | UNSAT | 72 | 549 | 80,638 | 40,320 | 232.718 |

All answers matched the known outcomes. The queens constraints require exactly
one queen per row and forbid shared columns and diagonals. In the pigeonhole
encoding every pigeon needs exactly one hole and each hole can hold at most
one pigeon. The observed conflict counts for h holes are h! on these four
instances. The extra hole from seven to eight multiplied conflicts by eight.
This motivates measuring both cost per propagation and work avoided by
learning. A single ordering of this encoding cannot predict performance on
other families.

The initial release and AddressSanitizer/UndefinedBehaviorSanitizer runs both
passed 512 exhaustive two-variable clause sets, 250 deterministic random
formulas compared to truth tables, and parser, model and budget checks. See
[the independent test program](../tests/check.py).
