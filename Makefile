CXX ?= c++
CXXFLAGS ?= -O3 -DNDEBUG
WARNINGS = -Wall -Wextra -Wpedantic -Wshadow
BUILD ?= build
PROGRAM = $(BUILD)/ksat
SOURCES = src/main.cpp src/dimacs.cpp src/dpll.cpp
OBJECTS = $(patsubst src/%.cpp,$(BUILD)/%.o,$(SOURCES))

.PHONY: all test sanitize clean
all: $(PROGRAM)

$(PROGRAM): $(OBJECTS)
	$(CXX) $(CXXFLAGS) $(LDFLAGS) $^ $(LDLIBS) -o $@

$(BUILD)/%.o: src/%.cpp
	@mkdir -p $(BUILD)
	$(CXX) $(CPPFLAGS) $(CXXFLAGS) $(WARNINGS) -std=c++17 -MMD -MP -c $< -o $@

-include $(OBJECTS:.o=.d)

test: $(PROGRAM)
	python3 tests/check.py $(PROGRAM)

sanitize:
	$(MAKE) BUILD=build/sanitize CXXFLAGS="-O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all -fno-pie" LDFLAGS=-no-pie test

clean:
	$(RM) -r build
