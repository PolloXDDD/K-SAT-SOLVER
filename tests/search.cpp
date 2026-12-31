#include "branching.hpp"
#include "solver.hpp"

#include <cstdint>
#include <iostream>
#include <random>
#include <stdexcept>

namespace {

void require(bool condition, const char* message) {
    if (!condition) throw std::logic_error(message);
}

bool brute_force(const ksat::Formula& f) {
    for (int mask = 0; mask < (1 << f.variables); ++mask) {
        bool all = true;
        for (const auto& clause : f.clauses) {
            bool any = false;
            for (int lit : clause) {
                const bool bit = (mask >> (std::abs(lit) - 1)) & 1;
                any |= bit == (lit > 0);
            }
            if (!any) {
                all = false;
                break;
            }
        }
        if (all) return true;
    }
    return false;
}

ksat::Formula generate(std::mt19937& rng, int round) {
    ksat::Formula f;
    const int n = f.variables = 3 + static_cast<int>(rng() % 7);
    const int count = (2 * n) + static_cast<int>(rng() % (5 * n));
    for (int i = 0; i < count; ++i) {
        const int k = round % 2 ? 3 : 2 + static_cast<int>(rng() % (n > 3 ? 3 : 2));
        ksat::Clause clause;
        unsigned used = 0;
        while (static_cast<int>(clause.size()) < k) {
            const int v = 1 + static_cast<int>(rng() % n);
            if (used & (1u << v)) continue;
            used |= 1u << v;
            clause.push_back((rng() & 1) ? v : -v);
        }
        f.clauses.push_back(std::move(clause));
    }
    return f;
}

void test_schedules() {
    ksat::RestartSchedule luby(ksat::Restart::luby);
    for (int scale : {1, 1, 2, 1, 1, 2, 4, 1, 1, 2, 1, 1, 2, 4, 8}) {
        for (int i = 0; i < 100 * scale; ++i) {
            require(!luby.due(), "early Luby restart");
            luby.observe(1);
        }
        require(luby.due(), "late Luby restart");
        luby.reset();
    }
    ksat::RestartSchedule glue(ksat::Restart::glue);
    for (int i = 0; i < 100; ++i) glue.observe(2);
    require(!glue.due(), "restart on constant glue");
    for (int i = 0; i < 10; ++i) glue.observe(10);
    require(glue.due(), "missing glue restart");
    glue.reset();
    require(!glue.due(), "missing restart cooldown");
}

} // namespace

int main() {
    test_schedules();
    ksat::BranchPolicy policy(ksat::Branching::adaptive);
    int input_count = 0;
    for (int epoch = 0; epoch < 100; ++epoch) {
        input_count += policy.input();
        for (int i = 0; i < 100; ++i) policy.observe(policy.input() ? 2 : 20);
        policy.restart();
    }
    require(input_count > 70 && input_count < 100, "UCB1 did not favor the stronger arm");
    std::mt19937 rng(2024);
    constexpr int total = 20000;
    int sat = 0;
    std::uint64_t learned = 0, deleted = 0;
    for (int i = 0; i < total; ++i) {
        const auto f = generate(rng, i);
        const bool expected = brute_force(f);
        sat += expected;
        ksat::Options opt;
        opt.reduce_interval = i % 4;
        opt.minimize = (i / 4) % 2;
        opt.branching = static_cast<ksat::Branching>((i / 8) % 6);
        opt.phase = static_cast<ksat::Phase>((i / 48) % 3);
        opt.restart = static_cast<ksat::Restart>((i / 144) % 3);
        const auto result = ksat::cdcl(f, opt);
        const auto baseline = ksat::dpll(f, {});
        for (const auto* answer : {&result, &baseline}) {
            if (answer->status != (expected ? ksat::Status::sat : ksat::Status::unsat) ||
                (expected && !ksat::satisfies(f, answer->model))) {
                std::cerr << "Mismatch at seed 2024, case " << i << '\n';
                return 1;
            }
        }
        learned += result.stats.learned;
        deleted += result.stats.deleted;
    }
    require(learned && deleted, "missing learning or reduction coverage");
    std::cout << "PASS: " << total << " DPLL/CDCL truth tables (" << sat << " SAT, "
              << total - sat << " UNSAT), " << learned << " learned, " << deleted << " deleted\n";
}
