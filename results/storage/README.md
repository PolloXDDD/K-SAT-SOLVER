# Storage measurements

Measured at revision [`f2ee04e7b`](https://github.com/PolloXDDD/K-SAT-SOLVER/commit/f2ee04e7b002e42bdd440b87e86fa695be85ea1f). Each solver had 5 s and 1,024 MiB of address space per run. There were 5 rounds.

All SAT witnesses passed independent clause checks. There are 0 verified refutations covering 0 distinct UNSAT inputs. A proof from another solver establishes the input's status for a proofless run.

Mean PAR-2 averages wall time over trials, charging twice the limit for a timeout or UNKNOWN. Lower is better. **All rounds** counts inputs solved in every repetition. Peak RSS includes timed-out processes. See [the protocol](../../docs/protocol.md).

## All

| Configuration | Solved trials | SAT | UNSAT | Timeouts | All rounds | Mean PAR-2 (s) | Median peak MiB | Max MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| vsids | 30/30 | 30 | 0 | 0 | 6/6 | 0.1383 | 14.37 | 64.21 |
| vector | 30/30 | 30 | 0 | 0 | 6/6 | 0.1967 | 29.88 | 133.38 |

## Files

The [trial log](runs.csv) includes the exact order and time and memory observations. See [summary](summary.csv), [family](families.csv) and [instance](instances.csv) tables for aggregated scores. The [proof log](proofs.csv) records checker outcomes and trace digests. [Metadata](metadata.json) records the commands and machine. SAT witnesses are deduplicated in `models.json.gz`. Each string stores variable signs in ID order with 1 for true, 0 for false and ? for unspecified.

[Paired comparisons](pairs.csv) require all rounds solved for an input to count as stable. The geometric mean divides baseline by candidate wall medians, excluding inputs with either median below 20 ms. Values above one favor the candidate. This secondary measure omits timeouts. PAR-2 includes them.
