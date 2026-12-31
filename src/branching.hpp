#pragma once

#include "heuristics.hpp"

#include <cmath>

namespace ksat {

// Choose a decision order only at restart boundaries. Both orders share
// one assignment trail, learned database, phase history and proof.
class BranchPolicy {
    struct Arm {
        std::uint64_t epochs = 0;
        double total_reward = 0;

        double upper_bound(double twice_log_total) const {
            assert(epochs);
            return total_reward / epochs + std::sqrt(twice_log_total / epochs);
        }
    };
    Arm activity, encounter;
    Branching mode;
    bool use_input;
    double inverse_glue = 0;
    std::uint64_t samples = 0;

public:
    explicit BranchPolicy(Branching choice) : mode(choice), use_input(mode == Branching::input) {}

    bool input() const { return use_input; }

    void observe(int glue) {
        if (mode != Branching::adaptive) return;
        inverse_glue += 1.0 / glue;
        ++samples;
    }

    void restart() {
        if (mode == Branching::alternate) {
            use_input = !use_input;
            return;
        }
        if (mode != Branching::adaptive) return;
        assert(samples);
        Arm& selected = use_input ? encounter : activity;
        ++selected.epochs;
        selected.total_reward += inverse_glue / samples;
        inverse_glue = 0;
        samples = 0;

        // UCB1 samples each arm once, then trades off mean reward against
        // a bonus for less frequently tried orders. Ties favor activity.
        const double bonus = 2.0 * std::log(static_cast<double>(activity.epochs + encounter.epochs));
        use_input = !encounter.epochs || encounter.upper_bound(bonus) > activity.upper_bound(bonus);
    }
};

class Decisions {
    std::vector<int> rank; // Empty selects numeric tie-breaking.
    VariableOrder heap;
    BranchPolicy policy;
    bool maintain_heap;
    bool update_scores;
    std::vector<int> by_input;
    int cursor = 0;

public:
    Decisions(int n, Branching mode)
        : heap(mode == Branching::input ? 0 : n, rank), policy(mode),
          maintain_heap(mode != Branching::input),
          update_scores(mode != Branching::input && mode != Branching::fixed) {
        if (mode != Branching::vsids && mode != Branching::fixed)
            rank.assign(n + 1, -1);
    }

    // The heap holds a reference to this object's rank vector.
    Decisions(const Decisions&) = delete;
    Decisions& operator=(const Decisions&) = delete;

    void encounter(int v) {
        if (!rank.empty() && rank[v] < 0) {
            rank[v] = static_cast<int>(by_input.size());
            by_input.push_back(v);
        }
        if (maintain_heap) heap.insert(v);
    }

    void unassign(int v) {
        if (maintain_heap) heap.insert(v);
        if (!rank.empty()) {
            assert(rank[v] >= 0);
            cursor = std::min(cursor, rank[v]);
        }
    }

    void bump(int v) { if (update_scores) heap.bump(v); }

    void learned(int glue) {
        if (update_scores) heap.decay();
        policy.observe(glue);
    }

    bool input() const { return policy.input(); }
    void restart() { policy.restart(); }

    int next(const Model& model) {
        if (!policy.input()) return heap.next(model);
        const int count = static_cast<int>(by_input.size());
        while (cursor < count && model[by_input[cursor]]) ++cursor;
        return cursor < count ? by_input[cursor] : 0;
    }
};

} // namespace ksat
