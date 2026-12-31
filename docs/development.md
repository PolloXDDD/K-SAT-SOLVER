# Development results

The [raw bundle](../results/development/README.md) contains all 1,152 trials
from 12 configurations on 32 formulas, three rounds each at a two-second
wall limit. This is the exploratory set. It includes related encodings and
does not represent an independent sample of SAT workloads.

![Twelve development configurations](../results/development/scores.svg)

## What changed the outcome?

Adaptive branching recorded the lowest mean PAR-2, 0.4391 seconds. Blind
alternation solved exactly as many trials, with mean PAR-2 of 0.4751 seconds.
The VSIDS baseline scored 0.5024 seconds. The average masks a strong reversal
between two families.

| Configuration | Pigeonhole solved | Pigeonhole PAR-2 (s) | Random 3-SAT solved | Random PAR-2 (s) |
|---|---:|---:|---:|---:|
| VSIDS | 15/21 | 1.4351 | 21/24 | 0.6962 |
| Ranked EVSIDS | 15/21 | 1.5244 | 21/24 | 0.7751 |
| Input order | 21/21 | 0.0590 | 9/24 | 2.6967 |
| Alternate | 21/21 | 0.2836 | 18/24 | 1.5845 |
| Adaptive | 21/21 | 0.2133 | 18/24 | 1.5090 |

The adaptive variant solved two additional pigeonhole inputs and lost one
random instance relative to VSIDS. Among 28 inputs solved in every round by
both, 14 took at least 20 ms in both median runs. The geometric mean of
VSIDS time divided by adaptive time on those 14 was 0.511. VSIDS was faster
on this restricted comparison. The PAR-2 advantage mainly reflects avoiding
timeouts. The two extra pigeonhole inputs were renamings of one problem,
which further limits the generality of the result.

Shuffling the clauses of the nine-pigeon input increased the adaptive conflict
count from 2,093 to 75,995. Stable tie-breaking protects against renamed
variables, but the order of clauses still matters. This observation and the
random-family regression led to the [feature-based follow-up](followup.md).

## Other controls

Under the same limits the simple DPLL engine solved 54/96 trials. The VSIDS
CDCL baseline solved 87/96. Disabling minimization reduced the count to
84/96 and disabling learned-clause reduction to 81/96. The LBD restart
schedule and Luby both solved 87/96. These are comparisons of individual
switches on this set. No universal restart or deletion policy follows.

## Correctness and evidence

There were 448 SAT trials, 528 UNSAT trials and 176 timeouts. Every SAT model
was validated against its canonical CNF. The witness archive contains 81
distinct bit strings. Seventeen distinct instances received UNSAT answers,
each backed by a DRAT-trim verification and separate LRAT replay. All
completed answers agreed. The random instance `random-250-2024` timed out
in every configuration. It is retained at the full penalty.

The exact [order and counters](../results/development/runs.csv),
[paired ratios](../results/development/pairs.csv) and
[proof checks](../results/development/proofs.csv) allow inspection of these
claims. See [the protocol](protocol.md) for limitations and commands.
