#pragma once

#include <algorithm>
#include <cstddef>
#include <utility>
#include <vector>

namespace ksat {

using Clause = std::vector<int>;

// Read-only iteration after parsing. Keep the reference representation
// available at compile time for matched storage experiments.
class InputClauses {
#ifdef KSAT_VECTOR_INPUT
    std::vector<Clause> nested;

public:
    void reserve(int count) { nested.reserve(std::min(count, 2000000)); }
    void append(Clause& clause) { nested.push_back(std::move(clause)); }
    auto begin() const { return nested.begin(); }
    auto end() const { return nested.end(); }
#else
    // Consecutive records: [width, literal_0, ..., literal_(width-1)].
    std::vector<int> words;

    class View {
        const int* record;

    public:
        explicit View(const int* p) : record(p) {}
        std::size_t size() const { return static_cast<std::size_t>(record[0]); }
        bool empty() const { return !record[0]; }
        int operator[](std::size_t i) const { return record[1 + i]; }
        int front() const { return record[1]; }
        const int* begin() const { return record + 1; }
        const int* end() const { return begin() + size(); }
    };

    class Iterator {
        std::vector<int>::const_iterator it;

    public:
        explicit Iterator(std::vector<int>::const_iterator pos) : it(pos) {}
        View operator*() const { return View(&*it); }
        bool operator!=(const Iterator& other) const { return it != other.it; }
        Iterator& operator++() {
            it += 1 + *it;
            return *this;
        }
    };

public:
    void reserve(int count) {
        // A binary clause needs three words. Cap speculation on untrusted headers.
        words.reserve(3 * std::min(count, 2000000));
    }
    void append(const Clause& clause) {
        words.push_back(static_cast<int>(clause.size()));
        words.insert(words.end(), clause.begin(), clause.end());
    }
    Iterator begin() const { return Iterator(words.begin()); }
    Iterator end() const { return Iterator(words.end()); }
#endif
};

} // namespace ksat
