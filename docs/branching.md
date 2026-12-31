# Can a solver keep a useful variable order after a renaming?

The first pilot suggested a concrete engineering question. In the standard
pigeonhole encoding consecutive variable IDs group the possible holes for one
pigeon. Changing those numbers leaves the logic intact, yet it can make a
numeric decision order visit an entirely different search tree.

The implementation in [branching.hpp](../src/branching.hpp) combines two
established ideas, a stable order derived from the input and online selection
of branching heuristics. The experiment concerns the two orders, tie-breaking,
reward and controls chosen here. It makes no claim of priority for adaptive
branching, bandits, or the underlying SAT algorithms.

## Six controls

| `--branch=` | Primary order | Equal scores | What it tests |
|---|---|---|---|
| `fixed` | Variable ID | — | Sensitivity to numbering |
| `input` | First appearance | — | Static order without dependence on IDs |
| `vsids` | EVSIDS | Variable ID | Conventional activity baseline |
| `ranked` | EVSIDS | First appearance | Changing only the tie-breaker |
| `alternate` | Switch between ranked and input after every restart | First appearance | Benefit of switching without feedback |
| `adaptive` | Select ranked or input at each restart using UCB1 | First appearance | Value of a quality signal over simple alternation |

The first appearance is measured in the normalized non-unit clauses. Variables
fixed by units never need to branch. A cursor identifies the earliest unassigned
variable in encounter order. Undoing an assignment moves that cursor back if
necessary. The EVSIDS heap keeps learning even during input-order epochs. Both
orders operate on the same trail, reasons, phases and learned clauses.

### Feedback

An epoch lasts from the start or the previous restart until the next actual
restart. The reward is the mean of `1 / LBD` over the clauses learned in the
epoch. LBD counts distinct levels in the minimized clause before backjumping.
Compact level sets get a higher reward. For a policy used in `n` completed
epochs out of `t`, its index is

```text
mean(epoch rewards) + sqrt(2 * ln(t) / n)
```

Try ranked first and input second. Then choose the higher index, breaking ties
in favor of ranked. When there is no restart, the two switching modes behave
like ranked. The selector uses no instance labels, timings, or external solver.
`--stats` reports decisions made in input order, order switches, restarts and
the sum of learned LBD values.

The confidence term is the conventional [UCB1 rule of Auer, Cesa-Bianchi and
Fischer](https://doi.org/10.1023/A:1013689704352). SAT search is nonstationary.
Epochs have different lengths and later epochs benefit from earlier learning,
so standard independent-reward guarantees do not carry over. A low LBD is
only a proxy for useful work. Input order itself can be bad, especially if the
clauses have been shuffled. Bandit-based SAT solvers are already represented
in the [2024 competition results](https://satcompetition.github.io/2024/results.html).

## Initial observation

The following counts are from a single deterministic run of each configuration
with default Luby restarts. The variable permutation uses seed 2024. The
problem is the generated 9-pigeon, 8-hole formula. All answers were UNSAT.

| Branching | Original conflicts | Renamed conflicts |
|---|---:|---:|
| fixed | 770 | 21,314 |
| input | 770 | 770 |
| vsids | 31,765 | 23,952 |
| ranked | 31,765 | 31,765 |
| alternate | 4,096 | 4,096 |
| adaptive | 2,093 | 2,093 |

The first version used numeric ties in both switching modes. Adaptive then
needed 2,326 conflicts on the renamed input. The change to encounter-order
ties removed that source of dependence. For this example, static input order
wins. One instance gives no general runtime ranking.

`make test` checks a stronger property on eight pigeons into seven holes.
For each of four modes and three renamings, the counters must match and
applying the inverse mapping to **every proof line** must recover the original
trace, including deletions. This test preserves the order of clauses and the
positions of literals inside them. It says nothing about arbitrary clause
permutations.
