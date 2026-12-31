# What the reference solvers contribute

The [lock file](../bench/references.lock) and [build script](../scripts/build_refs.sh)
pin the actual comparisons. These releases provide three useful points of
reference. The version labels matter because policies, defaults and data
structures change between releases.

| Implementation | Policies inspected in the pinned source | Relationship to this experiment |
|---|---|---|
| MiniSAT 2.2.0 | First-UIP learning, EVSIDS decay 0.95, full phase saving, deep clause minimization and Luby restarts with base 100. The simplifying driver preprocesses before search. | Closest control for the initial activity and restart settings. K-SAT-SOLVER uses one-step minimization and does no variable elimination. |
| CaDiCaL 1.9.4 | Score and queue variable orders, moving averages of learned glue, stabilization, reluctant restarts and optional trail reuse. Its search loop can probe, subsume and eliminate variables. | Motivates comparing activity with another order and comparing two restart schedules. Our restarts return to level zero. The experiment does not try to reproduce CaDiCaL's mode schedule. |
| Kissat sc2024 | Compact watches, binary fast path, stable and focused search with score and queue decisions, tiered learned-clause management, rephasing, probing and elimination. | Motivates storing binary implications directly. Our larger clauses use standard C++ containers. The memory experiment changes only the immutable input representation. |

The extra variable order here is **static first appearance in the input**.
The reference decision queues update their order during search. The adaptive
variant in this project switches between first appearance and activity at
actual restarts using the UCB1 reward in [the design note](branching.md).
Do not attribute any difference in whole-program runtime to a single row in
this table. Only controlled comparisons within the project isolate switches.

## Execution details

| Solver | Timed command, excluding executable prefix | Answer handling |
|---|---|---|
| K-SAT-SOLVER | `--branch=vsids INPUT`, `--branch=adaptive INPUT`, or `--branch=auto INPUT` | Standard output, complete model on SAT. |
| CaDiCaL 1.9.4 | `-q INPUT` | Standard output, default search settings. |
| MiniSAT 2.2.0 | `-verb=0 INPUT RESULT` | Read the separate result file, including the model. Preprocessing remains enabled. |
| Kissat sc2024 | `-q INPUT` | Standard output, default search settings. |

Each tool uses its own normal front end and is launched as a fresh process.
The benchmark seed controls case generation and job ordering. It does not
override a solver's internal seed. Process-start overhead and input parsing
are included in the wall times. No external preprocessor is used. The two
modern reference binaries can emit DRAT in a separate run. MiniSAT's driver
does not provide this proof interface.

## Source locations

* MiniSAT [search and defaults](https://github.com/niklasso/minisat/blob/eb01ad68b75bb3b34ff8657c37ad6a31faae0fc3/core/Solver.cc)
  and [simplifying driver](https://github.com/niklasso/minisat/blob/eb01ad68b75bb3b34ff8657c37ad6a31faae0fc3/simp/Main.cc).
* CaDiCaL [search](https://github.com/arminbiere/cadical/blob/e71bd58937e6513f71bd8c93d91578785c592721/src/internal.cpp),
  [decisions](https://github.com/arminbiere/cadical/blob/e71bd58937e6513f71bd8c93d91578785c592721/src/decide.cpp)
  and [restarts](https://github.com/arminbiere/cadical/blob/e71bd58937e6513f71bd8c93d91578785c592721/src/restart.cpp).
* Kissat [search](https://github.com/arminbiere/kissat/blob/1e56df6c9bd2e43b8d313df462fb792b0a5eb891/src/search.c),
  [decisions](https://github.com/arminbiere/kissat/blob/1e56df6c9bd2e43b8d313df462fb792b0a5eb891/src/decide.c),
  [propagation](https://github.com/arminbiere/kissat/blob/1e56df6c9bd2e43b8d313df462fb792b0a5eb891/src/proplit.h)
  and [reduction](https://github.com/arminbiere/kissat/blob/1e56df6c9bd2e43b8d313df462fb792b0a5eb891/src/reduce.c).

CaDiCaL 1.9.4 is the reference release named for the
[2024 hack track](https://satcompetition.github.io/2024/tracks.html#hack).
Kissat is built from its `sc2024` tag. These locally compiled programs are
compared only on the shared corpus in this repository. Official competition
scores use different data, hardware, limits and certification requirements.
