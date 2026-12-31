#pragma once

#include "solver.hpp"

#include <algorithm>
#include <cassert>
#include <utility>

namespace ksat {

// A variable is removed lazily when it reaches the top while assigned.
// Backtracking reinserts it only if it has already left the heap.
class VariableOrder {
    const std::vector<int>& rank;
    std::vector<int> heap;
    std::vector<int> position;
    std::vector<double> score;
    double increment = 1.0;

    bool higher(int x, int y) const {
        if (score[x] != score[y]) return score[x] > score[y];
        return rank.empty() ? x < y : rank[x] < rank[y];
    }

    void exchange(int i, int j) {
        std::swap(heap[i], heap[j]);
        position[heap[i]] = i;
        position[heap[j]] = j;
    }

    void raise(int i) {
        while (i > 0) {
            const int parent = (i - 1) / 2;
            if (!higher(heap[i], heap[parent])) break;
            exchange(i, parent);
            i = parent;
        }
    }

    void remove_top() {
        const int last = static_cast<int>(heap.size()) - 1;
        exchange(0, last);
        position[heap.back()] = -1;
        heap.pop_back();
        int i = 0;
        while (2 * i + 1 < last) {
            int child = 2 * i + 1;
            if (child + 1 < last && higher(heap[child + 1], heap[child])) ++child;
            if (!higher(heap[child], heap[i])) break;
            exchange(i, child);
            i = child;
        }
    }

public:
    VariableOrder(int n, const std::vector<int>& tie_rank)
        : rank(tie_rank), position(n + 1, -1), score(n + 1) {}

    void insert(int v) {
        if (position[v] >= 0) return;
        position[v] = static_cast<int>(heap.size());
        heap.push_back(v);
        raise(position[v]);
    }

    void bump(int v) {
        score[v] += increment;
        if (score[v] > 1e100) {
            for (auto& x : score) x *= 1e-100;
            increment *= 1e-100;
        }
        if (position[v] >= 0) raise(position[v]);
    }

    // Increasing the next bump is equivalent to decaying all previous scores.
    void decay() { increment /= 0.95; }

    int next(const Model& model) {
        while (!heap.empty() && model[heap.front()]) remove_top();
        return heap.empty() ? 0 : heap.front();
    }
};

class RestartSchedule {
    Restart policy;
    std::uint64_t u = 1, v = 1;
    std::uint64_t since_restart = 0;
    double fast = 0, slow = 0;

public:
    explicit RestartSchedule(Restart choice) : policy(choice) {}

    void observe(int glue) {
        ++since_restart;
        if (policy == Restart::glue) {
            if (!slow) slow = fast = glue;
            fast += (glue - fast) / 32;
            slow += (glue - slow) / 1024;
        }
    }

    bool due() const {
        switch (policy) {
        case Restart::luby: return since_restart >= 100 * v;
        case Restart::glue: return since_restart >= 50 && fast > 1.1 * slow;
        case Restart::none: return false;
        }
        return false;
    }

    void reset() {
        since_restart = 0;
        if (policy == Restart::luby) {
            // Reluctant doubling yields the Luby sequence 1, 1, 2, 1, 1, 2, 4, ...
            if ((u & -u) == v) {
                ++u;
                v = 1;
            } else {
                v *= 2;
            }
        }
    }
};

} // namespace ksat
