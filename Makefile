CXX ?= c++
CXXFLAGS ?= -O3 -DNDEBUG
WARNINGS = -Wall -Wextra -Wpedantic -Wshadow
BUILD ?= build
PROGRAM = $(BUILD)/ksat
SOURCES = src/main.cpp src/dimacs.cpp src/dpll.cpp src/cdcl.cpp
OBJECTS = $(patsubst src/%.cpp,$(BUILD)/%.o,$(SOURCES))

.PHONY: all test sanitize clean refs
all: $(PROGRAM)

$(PROGRAM): $(OBJECTS)
	$(CXX) $(CXXFLAGS) $(LDFLAGS) $^ $(LDLIBS) -o $@

$(BUILD)/%.o: src/%.cpp
	@mkdir -p $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $(WARNINGS) -std=c++17 -MMD -MP -c $< -o $@

-include $(OBJECTS:.o=.d)

$(BUILD)/search-test: tests/search.cpp $(filter-out $(BUILD)/main.o,$(OBJECTS))
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $(WARNINGS) -std=c++17 -Isrc $(LDFLAGS) $^ $(LDLIBS) -o $@

test: $(PROGRAM) $(BUILD)/search-test
	$(BUILD)/search-test
	python3 tests/check.py $(PROGRAM)
	python3 tests/check.py $(PROGRAM) --engine=dpll
	python3 tests/proof.py $(PROGRAM)
	PYTHONPATH=bench python3 tests/branching.py $(PROGRAM)
	PYTHONPATH=bench python3 tests/bench.py
	PYTHONPATH=bench python3 tests/scoring.py
	PYTHONPATH=bench python3 tests/long_trails.py $(PROGRAM)

sanitize:
	$(MAKE) BUILD=build/sanitize CXXFLAGS="-O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all -fno-pie" LDFLAGS=-no-pie test

refs:
	./scripts/build_refs.sh

clean:
	$(RM) -r build

$(BUILD)/measure: bench/measure.c
	@mkdir -p $(BUILD)
	$(CC) -std=gnu11 -O2 $(WARNINGS) $< -o $@

.PHONY: test-measure
test-measure: $(PROGRAM) $(BUILD)/measure
	python3 tests/measure.py

.PHONY: vector test-storage
vector:
	$(MAKE) BUILD=build/vector CPPFLAGS="$(CPPFLAGS) -DKSAT_VECTOR_INPUT" all

test-storage: $(PROGRAM) vector
	PYTHONPATH=bench python3 tests/storage.py
