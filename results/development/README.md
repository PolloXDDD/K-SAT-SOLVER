# Dev measurements

Measured at revision [`ff0cd1292`](https://github.com/PolloXDDD/K-SAT-SOLVER/commit/ff0cd1292e50e497dbcd38484246755229de23f5). Each solver had 2 s and 1,024 MiB of address space per run. There were 3 rounds.

All SAT witnesses passed independent clause checks. There are 17 verified refutations covering 17 distinct UNSAT inputs. A proof from another solver establishes the input's status for a proofless run.

Mean PAR-2 averages wall time over trials, charging twice the limit for a timeout or UNKNOWN. Lower is better. **All rounds** counts inputs solved in every repetition. Peak RSS includes timed-out processes. See [the protocol](../../docs/protocol.md).

## All

| Configuration | Solved trials | SAT | UNSAT | Timeouts | All rounds | Mean PAR-2 (s) | Median peak MiB | Max MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| adaptive | 90/96 | 42 | 48 | 6 | 30/32 | 0.4391 | 2.31 | 35.63 |
| alternate | 90/96 | 42 | 48 | 6 | 30/32 | 0.4751 | 2.38 | 34.13 |
| vsids | 87/96 | 42 | 45 | 9 | 29/32 | 0.5024 | 2.12 | 34.00 |
| glue | 87/96 | 42 | 45 | 9 | 29/32 | 0.5115 | 2.31 | 35.63 |
| ranked | 87/96 | 42 | 45 | 9 | 29/32 | 0.5438 | 2.25 | 34.00 |
| negative | 87/96 | 42 | 45 | 9 | 29/32 | 0.5510 | 2.31 | 34.00 |
| no-restart | 84/96 | 36 | 48 | 12 | 28/32 | 0.6584 | 2.25 | 42.63 |
| no-minimize | 84/96 | 42 | 42 | 12 | 28/32 | 0.6608 | 2.31 | 34.25 |
| no-reduce | 81/96 | 42 | 39 | 15 | 27/32 | 0.7684 | 2.25 | 34.00 |
| input | 75/96 | 30 | 45 | 21 | 25/32 | 0.9439 | 2.12 | 48.25 |
| fixed | 70/96 | 28 | 42 | 26 | 23/32 | 1.2163 | 2.25 | 48.25 |
| dpll | 54/96 | 18 | 36 | 42 | 18/32 | 1.7935 | 1.75 | 24.50 |

## Files

The [trial log](runs.csv) includes the exact order and time and memory observations. See [summary](summary.csv), [family](families.csv) and [instance](instances.csv) tables for aggregated scores. The [proof log](proofs.csv) records checker outcomes and trace digests. [Metadata](metadata.json) records the commands and machine. SAT witnesses are deduplicated in `models.json.gz`. Each string stores variable signs in ID order with 1 for true, 0 for false and ? for unspecified.

[Paired comparisons](pairs.csv) require all rounds solved for an input to count as stable. The geometric mean divides baseline by candidate wall medians, excluding inputs with either median below 20 ms. Values above one favor the candidate. This secondary measure omits timeouts. PAR-2 includes them.
