"""Exercise iterative search, very long clauses, root implications and output wrapping."""

import subprocess
import sys

from checks import parse_output


def solve(header, body, n, code, *flags):
    run = subprocess.run([sys.argv[1], *flags], input=header + body, capture_output=True,
                         timeout=25, text=True)
    assert run.returncode == code, (run.stderr, run.returncode)
    return parse_output(run.stdout, code, n)[1]


n = 50000
chain = "1 0\n" + "".join(f"-{v} {v + 1} 0\n" for v in range(1, n))
assert solve(f"p cnf {n} {n}\n", chain, n, 10) == "1" * n
solve(f"p cnf {n} {n+1}\n", chain + f"-{n} 0\n", n, 20)
# Each binary clause admits its first literal as a separate decision.
pairs = "".join(f"-{v} {v+1} 0\n" for v in range(1, n, 2))
assert solve(f"p cnf {n} {n//2}\n", pairs, n, 10, "--branch=input") == "0" * n
# Many false watches move before the last literal becomes mandatory.
long_clause = " ".join(map(str, range(1, 2002))) + " 0\n"
units = "".join(f"-{x} 0\n" for x in range(1, 2001))
assert solve("p cnf 2001 2001\n", long_clause + units, 2001, 10) == "0" * 2000 + "1"
assert solve("p cnf 2001 1\n", long_clause, 2001, 10, "--branch=ranked") == "0" * 2000 + "1"
print("PASS: 50,000-variable trails, wide clauses and wrapped witnesses")
