# Dev measurements

Measured at revision [`f2ee04e7b`](https://github.com/PolloXDDD/K-SAT-SOLVER/commit/f2ee04e7b002e42bdd440b87e86fa695be85ea1f). Each solver had 2 s and 1,024 MiB of address space per run. There were 3 rounds.

All SAT witnesses passed independent clause checks. There are 17 verified refutations covering 17 distinct UNSAT inputs. A proof from another solver establishes the input's status for a proofless run.

Mean PAR-2 averages wall time over trials, charging twice the limit for a timeout or UNKNOWN. Lower is better. **All rounds** counts inputs solved in every repetition. Peak RSS includes timed-out processes. See [the protocol](../../docs/protocol.md).

## All

| Configuration | Solved trials | SAT | UNSAT | Timeouts | All rounds | Mean PAR-2 (s) | Median peak MiB | Max MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| auto | 93/96 | 42 | 51 | 3 | 31/32 | 0.2555 | 2.12 | 17.64 |
| adaptive | 90/96 | 42 | 48 | 6 | 30/32 | 0.4489 | 2.19 | 17.64 |
| vsids | 87/96 | 42 | 45 | 9 | 29/32 | 0.4963 | 2.12 | 16.02 |
| ranked | 87/96 | 42 | 45 | 9 | 29/32 | 0.5266 | 2.12 | 16.02 |

## Files

The [trial log](runs.csv) includes the exact order and time and memory observations. See [summary](summary.csv), [family](families.csv) and [instance](instances.csv) tables for aggregated scores. The [proof log](proofs.csv) records checker outcomes and trace digests. [Metadata](metadata.json) records the commands and machine. SAT witnesses are deduplicated in `models.json.gz`. Each string stores variable signs in ID order with 1 for true, 0 for false and ? for unspecified.

[Paired comparisons](pairs.csv) require all rounds solved for an input to count as stable. The geometric mean divides baseline by candidate wall medians, excluding inputs with either median below 20 ms. Values above one favor the candidate. This secondary measure omits timeouts. PAR-2 includes them.
