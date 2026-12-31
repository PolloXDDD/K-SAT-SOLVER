# K-SAT-SOLVER

An experimental sequential Boolean satisfiability solver for DIMACS CNF. A formula
may mix clause widths. This first milestone is a complete, deliberately simple
DPLL baseline for later comparisons with clause learning.

## Try it

Use GNU Make and a C++17 compiler. Python 3.10+ runs the tests and experiments
with only its standard library.

```sh
make -j2
build/ksat --stats examples/sat.cnf
build/ksat examples/unsat.cnf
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
optional counters. See [the prototype experiment](docs/prototype.md).

The parser requires one `p cnf VARIABLES CLAUSES` header and an exact count of
zero-terminated clauses. It accepts comments on their own lines, blank lines,
clauses spanning lines and multiple clauses per line. Duplicate literals are
collapsed and tautologies discarded after counting. Empty clauses are retained.
The implementation allows up to 10,000,000 variables and signed 32-bit clause
counts, subject to available memory. Supply uncompressed text.

## Plan

1. Keep this DPLL implementation as an independent control.
2. Implement watched propagation, first-UIP learning, backjumping, branching
   and restart policies, with independently checkable UNSAT certificates.
3. Benchmark against pinned builds of CaDiCaL, MiniSAT and Kissat. Adapt the
   [SAT Competition 2024 Main Track](https://satcompetition.github.io/2024/tracks.html#main)
   conventions to local limits, reporting runtime, peak memory, PAR-2 and
   correctness on reproducible combinatorial encodings.
