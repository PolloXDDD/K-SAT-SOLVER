# Solver architecture

K-SAT-SOLVER is a single-threaded, one-shot SAT solver in C++17. All search
code is local. No reference solver is linked or invoked by `build/ksat`.
The interfaces in [solver.hpp](../src/solver.hpp) separate the formula, search
options, outcome and counters. The two engines share parsing and model validation.

## From text to a search state

[dimacs.cpp](../src/dimacs.cpp) reads one line at a time and uses a signed
marker per variable to normalize a clause in encounter order. Repeating a
literal changes nothing. Opposite signs make the entire clause true. The
original clause count is checked before returning. Variable IDs start at one.
The literal `-v` means the negation of variable `v`. An assignment holds -1,
0 or 1 for false, unset or true.

[Input storage](../src/input.hpp) packs each normalized clause as a length
followed by signed integers in a contiguous vector. The parser clears and
reuses its temporary clause. A read-only view is valid during iteration
after parsing. The development control built by `make vector` instead keeps
one vector per input clause. Both feed the same search and model checker.

The [DPLL baseline](prototype.md) scans whole clauses and remembers untried
branches. [CDCL](../src/cdcl.cpp) uses a trail, an implication reason and a
decision level for each assignment. A vector of trail offsets delimits decision
levels. Initial units belong to level zero. A decision opens a level only after
all implications at the preceding levels have been propagated.

## Propagation

For a newly true literal `p`, only the list watching `-p` needs inspection.
A watch stores an index and a blocking literal. A true blocker proves that
the clause is satisfied without looking up its other literals.

* A binary clause fits directly into a pair of watches. Its reason stores
  the one false antecedent. No second clause object is needed during search.
* Longer clauses hold their two watched literals in positions zero and one.
  If the other watch is not true, search for a non-false replacement. If none
  exists, the other watch must be assigned or the clause is conflicting.
* The loop compacts the list in place. When it returns early on a conflict it
  preserves the unread suffix. A propagated literal stays in position zero
  while its clause serves as a reason.

The trail doubles as a FIFO propagation queue. Backjumping truncates it,
resets the queue head to the retained length and reinserts any removed
variables into the decision heap. There is no need to reconstruct watch
positions. Undoing a decision relaxes the assignment.

## Learning and backjumping

Conflict analysis marks variables by conflict number. It walks the trail in
reverse, replacing the most recent current-level assignment in the conflicting
clause by its reason until just one current-level variable remains. This is the
first unique implication point (first UIP). Its false literal becomes the
asserting literal of the learned clause.

As a small example, consider `(-a or b)` and `(-a or -b)`. Choosing `a` true
implies both signs of `b`. Resolving on `b` gives the unit `-a`. The solver
can now assign `-a` at the root.

One-step minimization drops a lower-level literal only if all antecedents of
its reason are already in the cut or fixed at level zero. Reasons refer to
earlier trail positions, so these resolutions are acyclic. The highest
remaining level below the current one is the backjump target, or zero for
a unit. Its literal occupies the second watch. At the target all learned
literals but the first remain false, so the first can be propagated.
A contradiction at the root establishes UNSAT. Exhausting a user-specified
conflict budget without a conclusion yields UNKNOWN.

## Experimental controls

| Control | Policy and motivation |
|---|---|
| `--engine=dpll` | Chronological backtracking with full scans. A simple independent control for small formulas. |
| `--branch=vsids` | An indexed binary heap orders variables by exponentially decaying activity (EVSIDS). Every marked variable receives one bump per conflict. The bump grows by 1/0.95 after each conflict. Variables with equal scores use ascending ID. |
| `--branch=fixed` | Same heap and tie-breaker, with no bumps. This isolates variable selection while retaining learning and propagation. |
| `--phase=saved` | Start negative and reuse the last assigned sign. Alternatives are `negative` and `positive`. |
| `--restart=luby` | Use reluctant doubling to generate 100, 100, 200, 100, 100, 200, 400, … conflict intervals. |
| `--restart=glue` | Compare fast and slow exponential averages of learned literal block distance (LBD), the number of distinct decision levels. After 50 conflicts, restart if the fast average exceeds 1.1 times the slow one. Update weights are 1/32 and 1/1024. |
| `--restart=none` | Backjump normally and never restart. |
| `--no-minimize` | Retain the original first-UIP cut to measure the cost and value of minimization. |
| `--reduce=N` | Every N conflicts, consider learned non-binary clauses with LBD above two that are not live reasons. Discard the worse half by descending LBD, then oldest conflict use, then ID. Zero disables reduction. Default N is 2,000. |

The [branching experiment](branching.md) adds `input`, `ranked`, `alternate` and
`adaptive`. It evaluates encounter-order tie-breaking and a restart-time choice
between EVSIDS and the order in which variables first occur. The optional
[`auto` selector](followup.md) runs adaptive if a strict majority of normalized
clauses are binary and ranked EVSIDS otherwise.

Restart checks run at propagation fixed points with a nonempty decision stack.
A restart clears decisions and retains root facts, learned clauses, scores
and saved phases. Reduction frees literal storage and removes both watches
before clause indices are reused. The original formula remains available
for model checking. This costs memory, as do per-variable watch vectors and
per-clause allocations. There is no hard internal memory cap.

## Certificates and limitations

The CLI completes unused variables with false, then evaluates every normalized
clause before printing SAT. External tests evaluate models against the original
input. A CDCL run with `--proof=PATH` creates a fresh textual DRAT file. Each
addition is justified by reverse unit propagation (RUP). Deletions start with
`d`. Only an UNSAT run ends with the empty clause `0`. Discard incomplete
prefixes from SAT, UNKNOWN or interrupted runs. The independent DPLL engine
does not generate proofs.

The current design omits inprocessing, variable elimination, incremental
assumptions and parallel search. These omissions make comparisons with
full-featured reference solvers comparisons of complete programs. The flags
above allow controlled comparisons within this implementation.

## Technical references

* Davis, Logemann and Loveland (1962), [A machine program for theorem-proving](https://doi.org/10.1145/368273.368557).
* Moskewicz et al. (2001), [Chaff: Engineering an Efficient SAT Solver](https://doi.org/10.1145/378239.379017).
* Eén and Sörensson (2003), [An Extensible SAT-solver](https://doi.org/10.1007/978-3-540-24605-3_37), and the [MiniSAT 2.2.0 conflict analysis and search loop](https://github.com/niklasso/minisat/blob/eb01ad68b75bb3b34ff8657c37ad6a31faae0fc3/core/Solver.cc).
* Audemard and Simon (2009), [Predicting Learnt Clauses Quality in Modern SAT Solvers](https://www.ijcai.org/proceedings/2009/74).
* [CaDiCaL 1.9.4 restart policies](https://github.com/arminbiere/cadical/blob/e71bd58937e6513f71bd8c93d91578785c592721/src/restart.cpp), [Kissat sc2024 propagation](https://github.com/arminbiere/kissat/blob/1e56df6c9bd2e43b8d313df462fb792b0a5eb891/src/proplit.h) and [reduction](https://github.com/arminbiere/kissat/blob/1e56df6c9bd2e43b8d313df462fb792b0a5eb891/src/reduce.c). These projects also implement additional policies and optimizations.
* [DRAT-trim format and checker](https://github.com/marijnheule/drat-trim/tree/2e3b2dc0ecf938addbd779d42877b6ed69d9a985).
