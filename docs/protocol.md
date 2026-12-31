# Benchmark protocol

This plan fixes the development and evaluation sets before measuring their
solver runtimes. Experiments are local. No entry to a competition is implied.

[The follow-up plan](followup.md) records the additional `auto` candidate
chosen on development data, plus a six-input storage experiment. The original
development configuration and 345 held-out inputs are unchanged.

## Questions

1. Does encounter-order tie-breaking remove sensitivity to bijective variable
   renaming? Does that help when the clause order changes?
2. Does adaptive selection improve on both of its component policies and on
   blind alternation? What happens on different families?
3. Which individual CDCL controls matter here? How do the original EVSIDS
   configuration and the adaptive variant compare with three complete
   reference solvers, including memory use and timeouts?

## Scope and splits

The manifest generator in [suite.py](../bench/suite.py) is the source of
truth for parameters. Inputs are fixed before trial order is shuffled.

| Split | Instances | Use |
|---|---:|---|
| smoke | 8 | Exercise every solver adapter and checker |
| dev | 32 | Compare 12 configurations and inform design changes |
| structured | 40 | Five generated families, eight cases each |
| satlib | 305 | All cases from four public archives |
| final | 345 | Union of structured and satlib, held out from tuning |

The development set contains paired pigeonhole renamings, a shuffled clause
order, queens, graph coloring, Ramsey, Schur, van der Waerden and seeded
random 3-CNF cases. Published pilot observations concern development cases.
No two generated input files across smoke, dev, structured and satlib have
the same SHA-256. These splits share problem families. Renamings in a split
are paired observations and are not statistically independent.

The external set uses entire [SATLIB archives at UBC](https://www.cs.ubc.ca/~hoos/SATLIB/benchm.html).
There are 100 instances each of flat200-479 graph coloring, uf250-1065 and
uuf250-1065 random 3-SAT, and five DIMACS pigeonhole instances. Source archive
digests are pinned in [satlib.py](../bench/satlib.py). The importer reads
only regular CNF members into memory, strips comments and the legacy percent
trailer and reconstructs one clause per line without reordering literals or
clauses. No archive paths are extracted. The runner also hashes every
canonical CNF. The 345 evaluation cases have 221 SAT and 124 UNSAT labels.

## Competition guidance and local changes

The [2024 Main Track](https://satcompetition.github.io/2024/tracks.html#main)
is sequential, with 5,000 seconds and 128 GB per instance, SAT and UNSAT
certificates and PAR-2 scoring. The [metadata](https://satcompetition.github.io/2024/downloads/meta.csv)
list 400 competition instances. We use different instances, a shorter
wall-clock budget, a local shared Linux machine and no StarExec ranking.
The [format rules](https://satcompetition.github.io/2024/output.html) allow
partial models that satisfy every clause. The [competition rules](https://satcompetition.github.io/2024/rules.html)
treat a wrong answer as disqualifying. Here disagreement, a bad model, a
crash or a failed required certificate check invalidates a report.

* **Development.** Run all twelve project configurations in the development
  profile three times each, with statistics enabled and a 2,000 ms limit.
  Include the deliberately simple DPLL control. Single-switch ablations use
  VSIDS, Luby restarts, saved phases, minimization and reduction every 2,000
  conflicts as the reference point. The switching controls use ranked ties.
* **Evaluation.** Compare VSIDS and adaptive branching with CaDiCaL 1.9.4,
  MiniSAT 2.2.0 (simplifying driver) and Kissat sc2024. Use three rounds,
  a 5,000 ms limit and no statistics output. Any further candidate selected
  on development data must be identified before starting evaluation.
* **Resources.** One process at a time, the same CPU affinity, and a 1,024
  MiB address-space limit per solver. Record both wall and CPU times, plus
  child peak resident memory in KiB via Linux `wait4`. The address-space
  ceiling and measured resident set are different quantities. Run on
  uncompressed files with the same bytes for all solvers. The timed interval
  includes process creation, loading, preprocessing, solving and writing the
  answer. The small C supervisor avoids inheriting the Python driver's large
  memory footprint in the measured child. No cache flushing or CPU isolation
  is assumed. A shared host can introduce jitter.
* **Order.** The seed is 2024. In each round first shuffle instances, then
  shuffle solver order separately on each instance. Each trial is a fresh
  process. The order and individual observations are retained.
* **Correctness.** Timed runs write models and omit proof logging for all
  solvers, including the two engines without proof support (DPLL and MiniSAT).
  Check every SAT model against all original canonical clauses, reject an
  invalid status or exit code and compare answers across trials and against
  known labels. Re-run UNSAT instances outside the timer for independent
  proof checking. A verified proof establishes the formula's status. It
  cannot certify the internal reasoning of a different, proofless program.
  This separates checking overhead and prevents a proof-logging cost from
  falling on just some solvers.
* **Scoring.** Each solved trial contributes its measured wall seconds.
  A timeout or UNKNOWN contributes twice the wall limit. Calculate the sum
  over instances for each round, average these sums across rounds, and
  divide by the instance count for mean PAR-2. Lower is better. Report
  solve counts, timeout counts, peak RSS and results broken down by family.
  Medians of times on solved cases alone are susceptible to selection bias.
  The public archives dominate the pooled score, so also show the two
  evaluation splits separately. Do not infer a general speedup from quick
  cases near process startup time.

## Commands

Run from a clean checkout on Linux with GCC, GNU Make, Git, zlib development
headers and Python 3.10+.

```sh
make -j2 all build/measure
make refs
make test test-measure
python3 bench/runner.py smoke runs/check --profile all --repeats 1 --ms 1000 --stats
python3 bench/runner.py dev runs/development --profile development --ms 2000 --stats
python3 bench/runner.py final runs/evaluation --profile evaluation --ms 5000
```

The runner chooses the first available CPU by default. Use `--cpu N` to fix
another one. Use a new directory for each experiment. Repeating the same
invocation with `--resume` validates the stored plan, input and binary hashes
and completed job order before continuing. Output includes the original
metadata, canonical input manifest, a CSV of raw rows and deduplicated
witnesses. Generate inputs alone with `python3 bench/suite.py final`.

## Certification, scoring and replay

After the timing phase, run the following commands.

```sh
python3 bench/audit.py runs/check --mode full
python3 bench/audit.py runs/development --mode case
python3 bench/report.py runs/development --export results/development
python3 bench/audit.py runs/evaluation --mode full
python3 bench/report.py runs/evaluation --export results/evaluation
python3 bench/replay.py results/evaluation
```

The audit checks trial order and counts, status, exit code, model, hashes and
known answers. It requires the binaries used for timing. In `case` mode one
refutation per distinct UNSAT input suffices. Among successful proof producers
it prefers the project configuration with the lowest median completed time,
then a capable reference. In `ksat` mode it requests proofs from every
successful project CDCL variant, falling back to a reference if necessary.
In `full` mode it checks every successful proof producer on each distinct
UNSAT input. If only proofless engines succeeded it requests a separate
CaDiCaL refutation. Redundant timed repetitions share a single certification
run for that configuration and input.

The proof run has separate limits of 120 seconds for the producer, 600 seconds
per checker, and 3,072 MiB of address space per process. DRAT-trim must report
`s VERIFIED` and return zero. For project proofs the checker runs in RUP-only
mode, exports LRAT, and a separate `lrat-check` execution must also verify.
This is an independent software check. Neither tool is a formally verified
kernel. Reference DRAT can include stronger RAT steps. Input, proof and model
hashes bind the logs to specific artifacts. The archive omits potentially
large traces. Pass `--keep` to retain them locally, or regenerate them from
the pinned code. Add `--resume` to continue an interrupted audit with the
same parameters and binaries.

The scoring tool rejects incomplete schedules or missing verification.
Each exported directory contains raw trials, the input manifest, a compressed
witness archive, the proof ledger, environment and compiler details and
recomputed tables. The default replay regenerates the inputs, validates each
distinct input and model pair and recomputes the CSV summaries. It checks
proof coverage and log integrity only. Use `--proofs ksat` or `--proofs all`
to regenerate and verify the actual refutations, optionally with `--identical`
to compare their bytes. Replay with proof generation requires built binaries.
Different compilers can produce different valid search traces.

## Offline results explorer

Use the standard-library generator on an audited bundle. It embeds the trial
data, CSS and JavaScript in one HTML file. A browser can display it without
a server or external scripts.

```sh
python3 bench/explorer.py results/development --out build/development.html
python3 bench/figures.py results/development
```

Choose a family, known answer and round. Select a legend label to emphasize
one curve, sort the per-input scores or select an input to see recorded
wall time, CPU time, peak RSS, verdict and proof producers. The export
button writes a CSV of the selected trials. The table search only narrows
the inspection list.

The wall-limit slider is a **rescore** using the recorded completion times.
It cannot extrapolate beyond the measured limit. A solution returned after a
shortened limit now contributes twice the shorter limit. The observed memory
and raw trial rows stay unchanged. Cases with no solver finish have no
certificate in this run, even when their theoretical status is known.

To test the optional interface, install Python Playwright and Chromium and
run `PYTHONPATH=bench python3 tests/viewer.py results/development`. This
checks the desktop and mobile layouts, CSV agreement, filters, detail view
and downloads. Neither dependency is needed to build or use the report.

## Secondary sensitivity analysis

`python3 bench/diagnostics.py results/development` produces
`sensitivity.csv` from a validated bundle. The same command accepts the other
experiment directories. The primary metric remains mean PAR-2 at the measured
budget. These additional views help interpret it.

* Recompute the score for shorter budgets from recorded completion times.
  Runs without an accepted result remain unsolved at all shorter budgets.
* Split SAT and UNSAT using the known labels and verified discoveries.
  Unlabeled timeouts appear only in the overall score.
* Report minimum and maximum round solve counts. Count inputs decided every
  time, never, or only in some repetitions. A mixed input has both a
  completion and a timeout or UNKNOWN. Contradictory answers fail the audit.
* Compute each family's mean PAR-2 and take their unweighted mean. This
  gives every represented family the same weight regardless of archive size.
  The grouping follows the manifest. UF and UUF are separate families,
  and Schur and van der Waerden form the additive family.

These are descriptive views of the measured cases. Neither three repetitions
nor related permutations of one formula are independent samples of an
unknown population of SAT problems.
