#pragma once

#include <cstdint>
#include <cstdlib>
#include <iosfwd>
#include <vector>

namespace ksat {

using Clause = std::vector<int>;
using Model = std::vector<std::int8_t>; // 1-based: negative, unassigned, positive

struct Formula {
    int variables = 0;
    std::vector<Clause> clauses;
};

inline int value(const Model& model, int lit) {
    return lit > 0 ? model[lit] : -model[-lit];
}

Formula parse(std::istream& in);
bool satisfies(const Formula& formula, const Model& model);

enum class Status { unknown = 0, sat = 10, unsat = 20 };

struct Stats {
    std::uint64_t decisions = 0;
    std::uint64_t implications = 0;
    std::uint64_t conflicts = 0;
};

struct Options {
    std::uint64_t conflict_limit = 0; // zero means unlimited
};

struct Result {
    Status status = Status::unknown;
    Model model;
    Stats stats;
};

Result dpll(const Formula& formula, const Options& options);

} // namespace ksat
