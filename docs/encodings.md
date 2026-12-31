# Inputs and independent expectations

Generated formulas use direct, transparent encodings. An exactly-one
constraint consists of one positive clause for existence and one negative
binary clause per pair for uniqueness. The variables and clauses are emitted
in deterministic order. See [the generators](../bench/problems.py) and the
[fixed parameters](../bench/suite.py).

| Family | Variable meaning and constraints | Source of expected status |
|---|---|---|
| Pigeonhole | Variable (i,j) places pigeon i in hole j. Assign one hole per pigeon and allow at most one pigeon in each hole. | A placement exists iff pigeons ≤ holes. |
| Ordinary queens | A variable per square. Require one queen in each row and at most one in each column and diagonal. | All chosen sizes are at least four and satisfiable. |
| Toroidal queens | Use the same constraints, identifying diagonal indices modulo n. | [Pólya's condition](https://mathworld.wolfram.com/QueensProblem.html) gives SAT iff gcd(n,6) = 1. |
| Mycielski | One color per vertex. Forbid equal colors at endpoints. Starting at a single edge, each construction step adds copies of vertices with edges to original neighbors, and a new vertex adjacent to all copies. | [The graph M_k has chromatic number k](https://mathworld.wolfram.com/MycielskiGraph.html). |
| Ramsey | A variable per edge of a complete graph, true for red. For each r-set forbid all-red edges and for each b-set forbid all-blue edges. | SAT for n below [R(r,b)](https://mathworld.wolfram.com/RamseyNumber.html). The thresholds used are R(3,3)=6, R(3,4)=9, R(3,5)=14, R(3,6)=18 and R(4,4)=18. |
| Schur | One color for each number from 1 through n. For every x ≤ y with x+y ≤ n, forbid the same color for x, y and x+y. When x=y the exclusion is binary. | SAT up to and including [S(2)=4, S(3)=13, S(4)=44](https://mathworld.wolfram.com/SchurNumber.html). |
| Van der Waerden | One Boolean per integer. Use both a positive and a negative clause for each k-term arithmetic progression with positive step, to forbid either monochromatic color. | SAT below [W(2,3)=9, W(2,4)=35, W(2,5)=178](https://oeis.org/A005346). |
| Random 3-CNF | Choose three distinct variables per clause and sample independent signs. Generate round(4.26n) clauses with the recorded seed. | No label is assumed. Require a checked model or refutation before treating a case as decided. |

Some pigeonhole formulas are repeated with a permutation of variable IDs.
Both clause order and literal positions stay fixed. An additional development
case shuffles clauses while retaining numeric IDs. These are different tests.
The input-order strategies are expected to be insensitive only to the first.

The [SATLIB collection](https://www.cs.ubc.ca/~hoos/SATLIB/benchm.html) provides
the expected labels for the four external archives. Flat graph coloring and
UF are satisfiable, UUF and the DIMACS pigeonhole problems are unsatisfiable.
The DIMACS pigeonhole files use their own encoding. They do not have the same
clause set as the generated family.

Expected labels catch encoding and adapter errors. They are never passed to
the search routine. Independent model evaluation and proof checking are still
required. As another check, [the test suite](../tests/bench.py) enumerates
the exact model counts of twelve tiny encodings and their renamings.
