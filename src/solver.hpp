#pragma once

#include <cstdint>
#include <cstdlib>
#include <iosfwd>
#include <string>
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
    std::uint64_t propagations = 0;
    std::uint64_t learned = 0;
    std::uint64_t minimized = 0;
    std::uint64_t restarts = 0;
    std::uint64_t reductions = 0;
    std::uint64_t deleted = 0;
    std::uint64_t input_decisions = 0;
    std::uint64_t switches = 0;
    std::uint64_t glue_sum = 0;
};

enum class Restart { luby, glue, none };
enum class Branching { vsids, fixed, input, alternate, adaptive, ranked };
enum class Phase { saved, negative, positive };

struct Options {
    Restart restart = Restart::luby;
    Branching branching = Branching::vsids;
    Phase phase = Phase::saved;
    bool minimize = true;
    std::string proof_path;
    std::uint64_t reduce_interval = 2000;
    std::uint64_t conflict_limit = 0; // zero means unlimited
};

struct Result {
    Status status = Status::unknown;
    Model model;
    Stats stats;
};

Result cdcl(const Formula& formula, const Options& options);
Result dpll(const Formula& formula, const Options& options);

} // namespace ksat
