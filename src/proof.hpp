#pragma once

#include "solver.hpp"

#include <cstdio>
#include <stdexcept>

namespace ksat {

// Every learned addition is RUP. Deletions keep the checker's active
// database close to the solver's as search progresses.
class Proof {
    std::FILE* file = nullptr;

public:
    explicit Proof(const std::string& path) {
        if (!path.empty()) {
            file = std::fopen(path.c_str(), "wx");
            if (!file) throw std::runtime_error("cannot create new proof file: " + path);
        }
    }
    Proof(const Proof&) = delete;
    Proof& operator=(const Proof&) = delete;
    ~Proof() { if (file) std::fclose(file); }

    void add(const Clause& clause) {
        if (!file) return;
        for (int lit : clause) std::fprintf(file, "%d ", lit);
        std::fputs("0\n", file);
    }

    void erase(const Clause& clause) {
        if (!file) return;
        std::fputs("d ", file);
        add(clause);
    }

    void finish(Status status) {
        if (!file) return;
        if (status == Status::unsat) add({});
        const bool failed = std::ferror(file);
        const int error = std::fclose(file);
        file = nullptr;
        if (failed || error) throw std::runtime_error("proof write failed");
    }
};

} // namespace ksat
