#include "solver.hpp"
#include "branching.hpp"
#include "proof.hpp"

#include <algorithm>
#include <cassert>
#include <limits>
#include <stdexcept>
#include <utility>

namespace ksat {
namespace {

// A binary clause fits in a watch or a reason. For larger clauses, ref is
// a stable index, including when the database vector moves in memory.
struct Watch {
    int ref;
    int blocker;
};

struct Reason {
    int ref = -1;
    int other = 0; // false antecedent of a binary implication
};

struct Record {
    Clause lits;
    int glue; // zero for input clauses, otherwise literal block distance (LBD)
    std::uint64_t touched;
};

int index_of(int lit) { return 2 * std::abs(lit) + (lit < 0); }

class Search {
    const Options& options;
    Proof proof;
    Stats stats;
    Model model, saved;
    std::vector<int> level;
    std::vector<Reason> reason;
    std::vector<int> trail;
    std::vector<std::size_t> boundary;
    std::size_t head = 0;
    Decisions order;
    RestartSchedule schedule;

    std::vector<std::vector<Watch>> watches;
    std::vector<Record> database;
    std::vector<int> reusable;
    int first_learned = 0;
    std::uint64_t next_reduction;
    Clause binary_conflict = {0, 0};
    Clause learned;
    std::vector<std::uint64_t> seen, level_seen;

    int depth() const { return static_cast<int>(boundary.size()); }

    void assign(int lit, Reason because) {
        const int v = std::abs(lit);
        assert(!model[v]);
        model[v] = lit > 0 ? 1 : -1;
        saved[v] = model[v];
        level[v] = depth();
        reason[v] = because;
        trail.push_back(lit);
    }

    void imply(int lit, Reason because) {
        ++stats.implications;
        assign(lit, because);
    }

    template<class Range>
    Reason attach(const Range& clause, int glue) {
        assert(clause.size() >= 2);
        int ref = -1;
        if (clause.size() > 2) {
            if (reusable.empty()) {
                if (database.size() >= static_cast<std::size_t>(std::numeric_limits<int>::max()))
                    throw std::length_error("clause database exhausted");
                ref = static_cast<int>(database.size());
                database.push_back({Clause(clause.begin(), clause.end()), glue, stats.conflicts});
            } else {
                ref = reusable.back();
                reusable.pop_back();
                database[ref] = {Clause(clause.begin(), clause.end()), glue, stats.conflicts};
            }
        }
        const int a = clause[0], b = clause[1];
        watches[index_of(a)].push_back({ref, b});
        watches[index_of(b)].push_back({ref, a});
        return {ref, ref < 0 ? b : 0};
    }

    bool load(const Formula& formula) {
        for (const auto& clause : formula.clauses) {
            if (clause.empty()) return false;
            if (clause.size() == 1) {
                const int unit = clause.front();
                if (value(model, unit) < 0) return false;
                if (!value(model, unit)) imply(unit, {});
            } else {
                for (int lit : clause) order.encounter(std::abs(lit));
                attach(clause, 0);
            }
        }
        first_learned = static_cast<int>(database.size());
        return true;
    }

    const Clause* propagate();
    void backtrack(int target);
    int analyze(const Clause& conflict);
    bool redundant(int v) const;
    void reduce();
    Status solve();

public:
    Search(int n, const Options& config)
        : options(config), proof(config.proof_path), model(n + 1), saved(n + 1, -1),
          level(n + 1), reason(n + 1), order(n, config.branching), schedule(config.restart),
          watches(2 * (n + 1)), next_reduction(config.reduce_interval),
          seen(n + 1), level_seen(n + 1) {}

    Result run(const Formula& formula) {
        const Status status = load(formula) ? solve() : Status::unsat;
        proof.finish(status);
        return {status, std::move(model), stats};
    }
};

const Clause* Search::propagate() {
    while (head < trail.size()) {
        const int falsified = -trail[head++];
        ++stats.propagations;
        auto& list = watches[index_of(falsified)];
        std::size_t write = 0;
        for (std::size_t read = 0; read < list.size(); ++read) {
            const Watch watch = list[read];
            int other = watch.blocker;
            if (value(model, other) > 0) {
                list[write++] = watch;
                continue;
            }
            if (watch.ref >= 0) {
                auto& clause = database[watch.ref].lits;
                if (clause[0] == falsified) std::swap(clause[0], clause[1]);
                assert(clause[1] == falsified);
                other = clause[0];
                if (value(model, other) <= 0) {
                    std::size_t k = 2;
                    while (k < clause.size() && value(model, clause[k]) < 0) ++k;
                    if (k != clause.size()) {
                        std::swap(clause[1], clause[k]);
                        // The replacement cannot be falsified, so pushing to
                        // its watch list cannot invalidate the current list.
                        watches[index_of(clause[1])].push_back({watch.ref, other});
                        continue;
                    }
                }
            }
            list[write++] = {watch.ref, other};
            const int state = value(model, other);
            if (state > 0) continue;
            if (!state) {
                imply(other, {watch.ref, watch.ref < 0 ? falsified : 0});
                continue;
            }
            // Early return must retain every unvisited watch.
            while (++read < list.size()) list[write++] = list[read];
            list.resize(write);
            if (watch.ref >= 0) {
                auto& record = database[watch.ref];
                record.touched = stats.conflicts + 1;
                return &record.lits;
            }
            binary_conflict[0] = falsified;
            binary_conflict[1] = other;
            return &binary_conflict;
        }
        list.resize(write);
    }
    return nullptr;
}

void Search::backtrack(int target) {
    assert(0 <= target && target < depth());
    const auto mark = boundary[target];
    while (trail.size() > mark) {
        const int v = std::abs(trail.back());
        trail.pop_back();
        model[v] = 0;
        reason[v] = {};
        order.unassign(v);
    }
    boundary.resize(target);
    head = mark; // all assignments at retained levels were fully propagated
}

// A lower-level literal can be resolved away if the other literals in
// its reason are already represented in the cut or fixed at the root.
bool Search::redundant(int v) const {
    auto covered = [&](int lit) {
        const int x = std::abs(lit);
        return !level[x] || seen[x] == stats.conflicts;
    };
    const auto why = reason[v];
    if (why.ref < 0) return why.other && covered(why.other);
    const auto& lits = database[why.ref].lits;
    assert(std::abs(lits.front()) == v);
    return std::all_of(lits.begin() + 1, lits.end(), covered);
}

int Search::analyze(const Clause& conflict) {
    learned.clear();
    learned.push_back(0);
    int open = 0;
    auto visit = [&](int lit) {
        const int v = std::abs(lit);
        if (!level[v] || seen[v] == stats.conflicts) return;
        seen[v] = stats.conflicts;
        order.bump(v);
        if (level[v] == depth()) ++open;
        else learned.push_back(lit);
    };
    for (int lit : conflict) visit(lit);
    // Resolve in reverse trail order until exactly one current-level
    // literal remains. Its negation becomes the asserting assignment.
    auto cursor = trail.size();
    for (;;) {
        assert(open > 0 && cursor > 0);
        while (seen[std::abs(trail[--cursor])] != stats.conflicts) assert(cursor > 0);
        const int pivot = trail[cursor];
        if (--open == 0) {
            learned.front() = -pivot;
            break;
        }
        const auto why = reason[std::abs(pivot)];
        if (why.ref < 0) {
            assert(why.other != 0);
            visit(why.other);
        } else {
            auto& record = database[why.ref];
            record.touched = stats.conflicts;
            assert(record.lits[0] == pivot);
            for (std::size_t i = 1; i < record.lits.size(); ++i) visit(record.lits[i]);
        }
    }

    int target = 0;
    int glue = 1;
    std::size_t keep = 1;
    for (std::size_t i = 1; i < learned.size(); ++i) {
        const int v = std::abs(learned[i]);
        if (options.minimize && redundant(v)) {
            ++stats.minimized;
            continue;
        }
        learned[keep] = learned[i];
        const int d = level[v];
        if (level_seen[d] != stats.conflicts) {
            level_seen[d] = stats.conflicts;
            ++glue;
        }
        if (d > target) {
            target = d;
            std::swap(learned[keep], learned[1]);
        }
        ++keep;
    }
    learned.resize(keep);
    order.learned(glue);
    stats.glue_sum += glue;
    schedule.observe(glue);
    proof.add(learned);
    ++stats.learned;
    backtrack(target);
    return glue;
}

void Search::reduce() {
    ++stats.reductions;
    next_reduction = stats.conflicts + options.reduce_interval;
    std::vector<int> candidates;
    for (int ref = first_learned; ref < static_cast<int>(database.size()); ++ref) {
        const auto& record = database[ref];
        if (record.lits.empty() || record.glue <= 2) continue;
        // The propagated literal stays first for the lifetime of a reason.
        if (reason[std::abs(record.lits[0])].ref == ref) continue;
        candidates.push_back(ref);
    }
    if (candidates.size() < 2) return;
    std::sort(candidates.begin(), candidates.end(), [&](int a, int b) {
        const auto& x = database[a];
        const auto& y = database[b];
        if (x.glue != y.glue) return x.glue > y.glue;
        if (x.touched != y.touched) return x.touched < y.touched;
        return a < b;
    });
    candidates.resize(candidates.size() / 2);
    stats.deleted += candidates.size();
    for (int ref : candidates) {
        proof.erase(database[ref].lits);
        Clause().swap(database[ref].lits);
        reusable.push_back(ref);
    }
    // Detach before recycling. Binary watches have no database index.
    for (auto& list : watches)
        list.erase(std::remove_if(list.begin(), list.end(), [&](Watch w) {
            return w.ref >= first_learned && database[w.ref].lits.empty();
        }), list.end());
}

Status Search::solve() {
    for (;;) {
        if (const auto* conflict = propagate()) {
            ++stats.conflicts;
            if (!depth()) return Status::unsat;
            if (stats.conflicts == options.conflict_limit) return Status::unknown;
            const int glue = analyze(*conflict);
            const Reason why = learned.size() == 1 ? Reason{} : attach(learned, glue);
            imply(learned[0], why);
            continue;
        }
        if (options.reduce_interval && stats.conflicts >= next_reduction) reduce();
        const int v = order.next(model);
        if (!v) {
            for (auto& assignment : model)
                if (!assignment) assignment = -1;
            model[0] = 0;
            return Status::sat;
        }
        if (depth() && schedule.due()) {
            ++stats.restarts;
            backtrack(0);
            const bool was_input = order.input();
            order.restart();
            stats.switches += (was_input != order.input());
            schedule.reset();
            continue;
        }
        ++stats.decisions;
        stats.input_decisions += order.input();
        boundary.push_back(trail.size());
        const bool positive = options.phase == Phase::saved ? saved[v] > 0
                                                           : options.phase == Phase::positive;
        assign(positive ? v : -v, {});
    }
}

} // namespace

Result cdcl(const Formula& formula, const Options& options) {
    if (options.branching != Branching::automatic)
        return Search(formula.variables, options).run(formula);

    // A deterministic instance feature gates the adaptive policy. This
    // test is independent of numeric variable IDs and any instance label.
    std::size_t binary = 0, other = 0;
    for (const auto& clause : formula.clauses) {
        if (clause.size() == 2) ++binary;
        else ++other;
    }
    Options selected = options;
    selected.branching = binary > other ? Branching::adaptive : Branching::ranked;
    return Search(formula.variables, selected).run(formula);
}

} // namespace ksat
