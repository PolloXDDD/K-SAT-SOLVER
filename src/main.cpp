#include "solver.hpp"

#include <charconv>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string_view>

namespace {

std::uint64_t limit(std::string_view text) {
    std::uint64_t n;
    const auto end = text.data() + text.size();
    const auto parsed = std::from_chars(text.data(), end, n);
    if (parsed.ec != std::errc{} || parsed.ptr != end)
        throw std::runtime_error("expected a nonnegative conflict limit");
    return n;
}

void print_model(const ksat::Model& model) {
    // At most 32 literals per line, well below the competition limit.
    std::cout << "v";
    for (int i = 1; i < static_cast<int>(model.size()); ++i) {
        if (i > 1 && (i - 1) % 32 == 0) std::cout << "\nv";
        std::cout << ' ' << (model[i] > 0 ? i : -i);
    }
    std::cout << " 0\n";
}

} // namespace

int main(int argc, char** argv) try {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    ksat::Options options;
    bool stats = false;
    const char* path = nullptr;
    for (int i = 1; i < argc; ++i) {
        std::string_view arg(argv[i]);
        if (arg == "--help" || arg == "-h") {
            std::cout << "Usage: ksat [--stats] [--conflicts=N] [FILE|-]\n"
                         "Read DIMACS CNF. A conflict limit of 0 means unlimited.\n"
                         "Exit: 10 SAT, 20 UNSAT, 0 UNKNOWN, 1 error.\n";
            return 0;
        }
        if (arg == "--stats") stats = true;
        else if (arg.substr(0, 12) == "--conflicts=") options.conflict_limit = limit(arg.substr(12));
        else if (arg != "-" && !arg.empty() && arg[0] == '-')
            throw std::runtime_error("unrecognized option: " + std::string(arg));
        else if (path) throw std::runtime_error("expected at most one input file");
        else path = argv[i];
    }
    std::ifstream file;
    if (path && std::string_view(path) != "-") {
        file.open(path);
        if (!file) throw std::runtime_error("cannot open " + std::string(path));
    }
    const auto formula = ksat::parse(file.is_open() ? file : std::cin);
    const auto result = ksat::dpll(formula, options);
    if (stats) {
        std::cout << "c decisions " << result.stats.decisions << "\nc implications "
                  << result.stats.implications << "\nc conflicts " << result.stats.conflicts << '\n';
    }
    if (result.status == ksat::Status::sat) {
        if (!ksat::satisfies(formula, result.model))
            throw std::logic_error("internal error: invalid model");
        std::cout << "s SATISFIABLE\n";
        print_model(result.model);
    } else if (result.status == ksat::Status::unsat) {
        std::cout << "s UNSATISFIABLE\n";
    } else {
        std::cout << "s UNKNOWN\n";
    }
    if (!std::cout.flush()) throw std::runtime_error("output write failed");
    return static_cast<int>(result.status);
} catch (const std::exception& error) {
    std::cerr << "ksat: " << error.what() << '\n';
    return 1;
}
