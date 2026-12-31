# Development follow-up

The first development round exposed a trade-off. Adaptive switching made the
ordered pigeonhole inputs much easier, yet spent a substantial part of search
in a costly static order on random 3-CNF. Two changes are planned before the
held-out evaluation. All parameters below are fixed using development data
only. Evidence from this follow-up is exploratory.

## Branch selection by instance features

The `--branch=auto` candidate uses a single inexpensive feature available from
the normalized formula. If **more than half** of the clauses are binary it
uses adaptive branching. Otherwise it uses ranked EVSIDS. The strict majority
test is intentionally simple. Encodings with many binary exclusions may have
meaningful variable groups in their input order. A large binary share does
not guarantee useful groups. The gate never reads names, file paths, labels,
reference results or timings.

Both paths use encounter-order tie-breaking. In particular, a variable rename
does not affect which policy is selected. The threshold was chosen after
inspecting development families. It must be evaluated against both branches
on unseen cases, especially graph coloring. An auto run must have exactly
the same conflicts and decisions as its selected branch whenever both finish.

Use the same 32 development inputs, three rounds, 2,000 ms, 1,024 MiB and
seed 2024. Repeat VSIDS, ranked, adaptive and auto with the new input storage.
Compare both solved counts and PAR-2, plus the measurements on random cases.

## Storage control

The original parser stores a separate vector for every clause. The candidate
packs all normalized clauses into one contiguous vector of integers. Each
clause starts with its length. Parsing reuses a temporary literal vector and
the original clause order is unchanged. The watched database continues to
own mutable long clauses. A compile-time control keeps the previous nested
representation. Both representations reserve space based on the input header,
with a cap on speculative allocation.

Use queens of sizes 20, 36, 52, 68, 84 and 100, disjoint from the main suites.
Run the two storage builds with identical VSIDS options and five shuffled
rounds. The wall cap is 5,000 ms and the address-space limit is 1,024 MiB.
Compare child peak RSS, wall time, outcomes and counters. The separate
`make test-storage` test also checks byte-identical proof traces for matched
searches. Only use packed input in the evaluation after the checks pass.

```sh
make -j2 all build/measure
make vector
make test-storage
python3 bench/runner.py dev runs/followup --profile followup --ms 2000 --stats
python3 bench/runner.py storage runs/storage --profile storage --repeats 5 --stats
```

The final evaluation will include **VSIDS, adaptive and auto** together with
the three references. The 345 inputs, order seed, resource limits and scoring
rules stay as specified in [the original protocol](protocol.md). All three
project policies will be reported even if the selector underperforms.

## Measurements

The [follow-up run](../results/followup/README.md) contained 384 trials. Every
SAT model was checked. All 17 distinct UNSAT inputs have a verified proof.
The selector chose adaptive on 14 formulas and ranked on 18. All **93**
completed auto trials produced exactly the same model identifier, status
and search counters as the selected component. The one input missed by
every policy was `random-250-2024`.

![Comparison of four branching policies](../results/followup/scores.svg)

Auto resolved the EVSIDS timeouts on the two related ten-pigeon cases and
retained a solution on `random-220-2025`, where adaptive timed out. Its
mean PAR-2 fell to 0.2555 seconds from 0.4963 seconds for the VSIDS baseline
in this matched experiment. The gate was chosen using these families, so
this 48.5% decrease is a development observation.

The [storage experiment](../results/storage/README.md) yielded identical
answers, models and counters in all 30 matched pairs. On the largest input,
100 queens, median peak RSS fell from 133.38 to 64.21 MiB (51.9%) and
median wall time fell from 535.35 to 359.77 ms (32.8%). The gain includes
parsing and destruction of the input. These instances have many short
clauses. The savings need not transfer to inputs with fewer, longer clauses.

![Peak memory on six queens instances](../results/storage/storage.svg)

Both layouts remain available. Packed input is used by default in the final
comparison. To regenerate any figure use `python3 bench/figures.py` followed
by its bundle directory.
