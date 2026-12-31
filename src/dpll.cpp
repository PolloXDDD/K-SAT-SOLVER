#include "solver.hpp"

namespace ksat {
namespace {

struct Branch {
    std::size_t mark;
    int first;
};

// Scan to a fixed point. Return false on conflict, or leave a literal from
// the first unresolved clause in 'next' (zero if every clause is true).
bool propagate(const Formula& formula, Model& model, Clause& trail, int& next, Stats& stats) {
    std::size_t before;
    do {
        before = trail.size();
        next = 0;
        for (const Clause& clause : formula.clauses) {
            int free = 0, candidate = 0;
            bool satisfied = false;
            for (int lit : clause) {
                const int val = value(model, lit);
                if (val > 0) {
                    satisfied = true;
                    break;
                }
                if (!val) {
                    ++free;
                    candidate = lit;
                }
            }
            if (satisfied) continue;
            if (!free) return false;
            if (free == 1) {
                model[std::abs(candidate)] = candidate > 0 ? 1 : -1;
                trail.push_back(candidate);
                ++stats.implications;
            } else if (!next) {
                next = candidate;
            }
        }
    } while (before != trail.size());
    return true;
}

} // namespace

Result dpll(const Formula& formula, const Options& options) {
    Result result;
    Model& model = result.model;
    model.resize(formula.variables + 1);
    Clause trail;
    std::vector<Branch> branches;
    for (;;) {
        int lit = 0;
        if (propagate(formula, model, trail, lit, result.stats)) {
            if (!lit) {
                for (int v = 1; v <= formula.variables; ++v)
                    if (!model[v]) model[v] = -1;
                result.status = Status::sat;
                return result;
            }
            branches.push_back({trail.size(), lit});
        } else {
            ++result.stats.conflicts;
            if (branches.empty()) {
                result.status = Status::unsat;
                return result;
            }
            if (result.stats.conflicts == options.conflict_limit) return result;
            // Popping the frame before the second branch avoids revisiting it.
            const auto branch = branches.back();
            branches.pop_back();
            while (trail.size() > branch.mark) {
                model[std::abs(trail.back())] = 0;
                trail.pop_back();
            }
            lit = -branch.first;
        }
        ++result.stats.decisions;
        model[std::abs(lit)] = lit > 0 ? 1 : -1;
        trail.push_back(lit);
    }
}

} // namespace ksat
