#include "solver.hpp"

#include <charconv>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string_view>

namespace {

constexpr const char* help = R"(Usage: ksat [options] [FILE|-]
Read DIMACS CNF from FILE or standard input.
  --engine=cdcl|dpll              Search engine (default cdcl)
  --conflicts=N                   Conflict budget (0 means unlimited)
  --stats                         Print counters as comment lines
  --help                          Print this help

CDCL options:
  --proof=PATH                    Create a new textual DRAT proof file
  --branch=POLICY                 vsids (default), fixed, ranked, input,
                                  alternate, adaptive or auto
  --phase=saved|negative|positive Decision polarity (default saved)
  --restart=luby|glue|none        Restart schedule (default luby)
  --reduce=N                      Reduce every N conflicts (default 2000, 0 disables)
  --no-minimize                   Keep all literals from the first-UIP cut

Exit: 10 SAT, 20 UNSAT, 0 UNKNOWN or help, 1 error.
)";

std::uint64_t limit(std::string_view text) {
    std::uint64_t n;
    const auto end = text.data() + text.size();
    const auto parsed = std::from_chars(text.data(), end, n);
    if (parsed.ec != std::errc{} || parsed.ptr != end)
        throw std::runtime_error("expected a nonnegative integer");
    return n;
}

struct Command {
    ksat::Options options;
    bool dpll = false, stats = false, usage = false;
    const char* path = nullptr;
};

Command parse_command(int argc, char** argv) {
    Command cmd;
    auto& opt = cmd.options;
    bool cdcl_option = false;
    for (int i = 1; i < argc; ++i) {
        const std::string_view arg(argv[i]);
        const auto eq = arg.find('=');
        const auto key = arg.substr(0, eq);
        const auto param = arg.substr(eq == arg.npos ? arg.size() : eq + 1);
        if (arg == "--help" || arg == "-h") cmd.usage = true;
        else if (arg == "--stats") cmd.stats = true;
        else if (arg == "--engine=dpll") cmd.dpll = true;
        else if (arg == "--engine=cdcl") cmd.dpll = false;
        else if (key == "--conflicts") opt.conflict_limit = limit(param);
        else if (arg == "-" || arg.empty() || arg[0] != '-') {
            if (cmd.path) throw std::runtime_error("expected at most one input file");
            cmd.path = argv[i];
        } else {
            cdcl_option = true;
            if (key == "--proof" && !param.empty()) opt.proof_path = param;
            else if (key == "--reduce") opt.reduce_interval = limit(param);
            else if (arg == "--branch=vsids") opt.branching = ksat::Branching::vsids;
            else if (arg == "--branch=fixed") opt.branching = ksat::Branching::fixed;
            else if (arg == "--branch=ranked") opt.branching = ksat::Branching::ranked;
            else if (arg == "--branch=input") opt.branching = ksat::Branching::input;
            else if (arg == "--branch=alternate") opt.branching = ksat::Branching::alternate;
            else if (arg == "--branch=auto") opt.branching = ksat::Branching::automatic;
            else if (arg == "--branch=adaptive") opt.branching = ksat::Branching::adaptive;
            else if (arg == "--phase=saved") opt.phase = ksat::Phase::saved;
            else if (arg == "--phase=negative") opt.phase = ksat::Phase::negative;
            else if (arg == "--phase=positive") opt.phase = ksat::Phase::positive;
            else if (arg == "--restart=luby") opt.restart = ksat::Restart::luby;
            else if (arg == "--restart=glue") opt.restart = ksat::Restart::glue;
            else if (arg == "--restart=none") opt.restart = ksat::Restart::none;
            else if (arg == "--no-minimize") opt.minimize = false;
            else throw std::runtime_error("invalid option: " + std::string(arg));
        }
    }
    if (cmd.dpll && cdcl_option) throw std::runtime_error("CDCL option supplied to DPLL");
    return cmd;
}

void print_model(const ksat::Model& model) {
    std::cout << "v";
    for (int i = 1; i < static_cast<int>(model.size()); ++i) {
        if (i > 1 && (i - 1) % 32 == 0) std::cout << "\nv";
        std::cout << ' ' << (model[i] > 0 ? i : -i);
    }
    std::cout << " 0\n";
}

void print_stats(const ksat::Stats& stats, bool dpll) {
    std::cout << "c decisions " << stats.decisions << "\nc implications " << stats.implications
              << "\nc conflicts " << stats.conflicts << '\n';
    if (!dpll)
        std::cout << "c propagations " << stats.propagations << "\nc learned " << stats.learned
                  << "\nc minimized " << stats.minimized << "\nc restarts " << stats.restarts
                  << "\nc reductions " << stats.reductions << "\nc deleted " << stats.deleted
                  << "\nc input_decisions " << stats.input_decisions << "\nc switches " << stats.switches
                  << "\nc glue_sum " << stats.glue_sum << '\n';
}

} // namespace

int main(int argc, char** argv) try {
    std::ios::sync_with_stdio(false);
    std::cin.tie(nullptr);
    const auto cmd = parse_command(argc, argv);
    if (cmd.usage) {
        std::cout << help;
        return 0;
    }
    std::ifstream file;
    if (cmd.path && std::string_view(cmd.path) != "-") {
        file.open(cmd.path);
        if (!file) throw std::runtime_error("cannot open " + std::string(cmd.path));
    }
    const auto formula = ksat::parse(file.is_open() ? file : std::cin);
    const auto result = cmd.dpll ? ksat::dpll(formula, cmd.options) : ksat::cdcl(formula, cmd.options);
    if (cmd.stats) print_stats(result.stats, cmd.dpll);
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
