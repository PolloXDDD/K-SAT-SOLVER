"""Black-box checks against an independent truth table and the original clauses."""

import itertools
import random
import subprocess
import sys
from pathlib import Path


def truth_table(n, clauses):
    for assignment in itertools.product((False, True), repeat=n):
        if all(any(assignment[abs(x) - 1] == (x > 0) for x in c) for c in clauses):
            return True
    return False


def cases(seed=2024, count=250):
    # Each variable is absent, positive or negative. Include the empty clause.
    possible = [tuple(x for x in pair if x) for pair in itertools.product((0, 1, -1), (0, 2, -2))]
    for bits in range(1 << len(possible)):
        yield 2, [c for j, c in enumerate(possible) if bits >> j & 1]
    rng = random.Random(seed)
    for i in range(count):
        n = rng.randint(1, 8)
        clauses = []
        for _ in range(rng.randint(0, 6 * n)):
            size = rng.randint(0, 6) if i % 3 == 0 else 3
            clauses.append(tuple(rng.choice((-1, 1)) * rng.randint(1, n) for _ in range(size)))
        yield n, clauses


def dimacs(n, clauses):
    return f"p cnf {n} {len(clauses)}\n" + "".join(
        " ".join(map(str, (*clause, 0))) + "\n" for clause in clauses
    )


def invoke(command, data):
    return subprocess.run(command, input=data, capture_output=True, text=True, timeout=10)


def check(command, n, clauses, data=None):
    data = dimacs(n, clauses) if data is None else data
    result = invoke(command, data)
    sat = truth_table(n, clauses)
    assert result.returncode == (10 if sat else 20), (command, data, result)
    lines = result.stdout.splitlines()
    assert all(line.startswith(("s ", "v ", "c ")) and len(line) <= 4096 for line in lines)
    assert [line for line in lines if line.startswith("s ")] == [
        "s SATISFIABLE" if sat else "s UNSATISFIABLE"
    ]
    values = [int(x) for line in lines if line.startswith("v ") for x in line.split()[1:]]
    if sat:
        assert values and values[-1] == 0 and sorted(map(abs, values[:-1])) == list(range(1, n + 1))
        assert all(any(lit in values for lit in clause) for clause in clauses), (data, result)
    else:
        assert not values


def main():
    command = [str(Path(sys.argv[1]).resolve()), *sys.argv[2:]]
    for total, (n, clauses) in enumerate(cases(), 1):
        check(command, n, clauses)
    check(command, 0, [])
    check(command, 0, [()])
    check(command, 1000, [(1, -1000)], " c test\r\n p cnf 1000 1\n 1\n c comment\n-1000 0")
    check(command, 2, [(1, -1), (2, 2)], "p cnf 2 2\n1 -1 0 2 2 0")
    for bad in (
        "", "1 0", "p cnf 2 1\n1", "p cnf 1 2\n1 0", "p cnf 1 0\n0",
        "p cnf 2 1\n-3 0", "p cnf 1 1\n-2147483648 0", "p cnf 1 1\n1x 0",
        "p cnf 1 0\np cnf 1 0", "p cnf -1 0", "p cnf 2 -1", "p cnf 0 1 0",
        "p cnf 9999999999999999 0", "p cnf 0", "p sat 1 0", "p cnf 1 1\n1 -1",
    ):
        result = invoke(command, bad)
        assert result.returncode == 1 and result.stderr and not result.stdout, (bad, result)
    example = Path(__file__).resolve().parents[1] / "examples/unsat.cnf"
    limited = invoke([*command, "--conflicts=1", str(example)], "")
    assert limited.returncode == 0 and limited.stdout == "s UNKNOWN\n", limited
    for option in ("--bad", "--conflicts=-1", "--conflicts=", "--conflicts=10a"):
        assert invoke([*command, option], "p cnf 0 0\n").returncode == 1
    print(f"PASS: {total} truth tables, edge cases, malformed input and conflict budget")


if __name__ == "__main__":
    main()
