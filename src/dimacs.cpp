#include "solver.hpp"

#include <algorithm>
#include <charconv>
#include <cctype>
#include <istream>
#include <stdexcept>
#include <string>
#include <string_view>

namespace ksat {
namespace {

std::string_view token(std::string_view& line) {
    while (!line.empty() && std::isspace(static_cast<unsigned char>(line.front())))
        line.remove_prefix(1);
    std::size_t size = 0;
    while (size < line.size() && !std::isspace(static_cast<unsigned char>(line[size])))
        ++size;
    const auto word = line.substr(0, size);
    line.remove_prefix(size);
    return word;
}

[[noreturn]] void invalid(std::size_t line, const char* message) {
    throw std::runtime_error("line " + std::to_string(line) + ": " + message);
}

int number(std::string_view word, std::size_t line) {
    int n = 0;
    if (word.empty()) invalid(line, "missing integer");
    const auto end = word.data() + word.size();
    const auto parsed = std::from_chars(word.data(), end, n);
    if (parsed.ec != std::errc{} || parsed.ptr != end)
        invalid(line, "expected a signed 32-bit integer");
    return n;
}

} // namespace

Formula parse(std::istream& in) {
    Formula result;
    int expected = -1, read = 0;
    std::size_t lineno = 0;
    std::string buffer;
    Clause clause;
    Model signs;
    bool tautology = false;
    while (std::getline(in, buffer)) {
        ++lineno;
        std::string_view line(buffer);
        auto word = token(line);
        if (word.empty() || word == "c") continue;
        if (word == "p") {
            if (expected != -1 || token(line) != "cnf") invalid(lineno, "expected one p cnf header");
            result.variables = number(token(line), lineno);
            expected = number(token(line), lineno);
            if (result.variables < 0 || result.variables > 10000000 || expected < 0 || !token(line).empty())
                invalid(lineno, "invalid header counts or extra fields");
            signs.resize(result.variables + 1);
            result.clauses.reserve(expected);
            continue;
        }
        if (expected == -1) invalid(lineno, "clause before header");
        for (; !word.empty(); word = token(line)) {
            if (read == expected) invalid(lineno, "extra data after last clause");
            const int lit = number(word, lineno);
            if (lit < -result.variables || lit > result.variables) invalid(lineno, "literal out of range");
            if (lit == 0) {
                // Count the original clause, even when it is always true.
                ++read;
                for (int x : clause) signs[std::abs(x)] = 0;
                if (!tautology) result.clauses.append(clause);
                clause.clear();
                tautology = false;
            } else if (value(signs, lit) < 0) {
                tautology = true;
            } else if (!value(signs, lit)) {
                signs[std::abs(lit)] = lit > 0 ? 1 : -1;
                clause.push_back(lit);
            }
        }
    }
    if (in.bad()) throw std::runtime_error("input read failed");
    if (expected == -1) throw std::runtime_error("missing p cnf header");
    if (!clause.empty()) throw std::runtime_error("unterminated clause");
    if (read != expected) throw std::runtime_error("too few clauses");
    return result;
}

bool satisfies(const Formula& formula, const Model& model) {
    if (model.size() != static_cast<std::size_t>(formula.variables + 1)) return false;
    for (const auto& clause : formula.clauses)
        if (std::none_of(clause.begin(), clause.end(), [&](int lit) { return value(model, lit) > 0; }))
            return false;
    return true;
}

} // namespace ksat
