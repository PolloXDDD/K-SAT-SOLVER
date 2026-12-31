# K-SAT-SOLVER

An experimental sequential Boolean satisfiability solver for DIMACS CNF. A formula
may mix clause widths. The default engine uses conflict-driven clause learning
(CDCL). A small chronological DPLL engine serves as a control. Both are
implemented here in C++17. Read the [architecture](docs/architecture.md) or
[the initial pilot](docs/prototype.md).

## Try it

Use GNU Make and a C++17 compiler. Python 3.10+ runs the tests and experiments
with only its standard library.

```sh
make -j2
build/ksat --stats examples/sat.cnf
build/ksat --branch=fixed examples/unsat.cnf
build/ksat --engine=dpll examples/sat.cnf
printf 'p cnf 1 1\n-1 0\n' | build/ksat
make test
make sanitize
python3 bench/prototype.py
```

The exit status is **10** for SAT, **20** for UNSAT, **0** for UNKNOWN and
**1** on errors. Treat 10 and 20 as successful answers in scripts.
Use `--conflicts=N` for a deterministic search budget (zero disables the
limit). An omitted path or `-` reads standard input. The solver emits a
complete model on SAT, checks it before printing, and uses `c` lines for
optional counters. Run `build/ksat --help` for all options.

The parser requires one `p cnf VARIABLES CLAUSES` header and an exact count of
zero-terminated clauses. It accepts comments on their own lines, blank lines,
clauses spanning lines and multiple clauses per line. Duplicate literals are
collapsed and tautologies discarded after counting. Empty clauses are retained.
The implementation allows up to 10,000,000 variables and signed 32-bit clause
counts, subject to available memory. Supply uncompressed text.

## Verify an UNSAT answer

`make refs` uses Git, GCC, G++, GNU Make, zlib development headers and a
network connection. It fetches the four [pinned upstream checkouts](bench/references.lock)
into the ignored `.deps` directory and builds CaDiCaL 1.9.4, MiniSAT 2.2.0
(simplifying driver), Kissat sc2024, DRAT-trim and lrat-check. For an offline
solver build and tests, only the tools in the first section are needed.
The [comparison notes](docs/references.md) describe the front ends, search
policies and settings of the reference implementations.

```sh
make refs
# Use new output files. The solver refuses to overwrite an existing proof.
build/ksat --proof=proof.out examples/unsat.cnf
.deps/bin/drat-trim examples/unsat.cnf proof.out -U -L build/proof.lrat
.deps/bin/lrat-check examples/unsat.cnf build/proof.lrat
```

Only CDCL generates proofs. The checker validates each required addition by
reverse unit propagation and can export a trace for the second checker.
A file produced by a SAT, UNKNOWN or interrupted run is not a refutation.

## Experimental branching

```sh
build/ksat --branch=adaptive --stats examples/unsat.cnf
python3 bench/suite.py dev
build/ksat --branch=adaptive --stats runs/dev/inputs/php-9-8-renamed.cnf
```

At restarts, the adaptive policy uses the quality of learned clauses to choose
between variable activity and first appearance in the input. See the
[experiment and six controls](docs/branching.md) for the design and an early
result on variable renaming. The two-variable example normally finishes
before a restart. The larger example exercises the selector.

## Experiments

The [development results](docs/development.md) include 1,152 runs and all
[raw measurements](results/development/README.md). The
[follow-up](docs/followup.md) evaluates `--branch=auto` and compares flat
and nested input storage. The [benchmark protocol](docs/protocol.md)
describes the [SAT Competition 2024](https://satcompetition.github.io/2024/)
guidance, local limits, scoring and certificate checks. Read about the
[combinatorial encodings](docs/encodings.md) and their known outcomes.

```sh
# Rebuild development inputs, check archived models and recompute the tables.
python3 bench/replay.py results/development
# With the reference tools installed, also regenerate all 17 proof traces.
python3 bench/replay.py results/development --proofs all
```

For an offline interactive report, run
`python3 bench/explorer.py results/development --out build/development.html`
and open the generated file in a browser. Filter results, inspect trial
measurements, export a CSV or rescore at a shorter timeout. This uses the
published data and needs no server.
