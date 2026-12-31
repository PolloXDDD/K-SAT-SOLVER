"""Replay all additions on small refutations with naive unit propagation."""

import itertools
import sys
import tempfile
from pathlib import Path

from check import dimacs, invoke


def conflict(clauses, assumptions):
    true = set(assumptions)
    while True:
        before = len(true)
        for clause in clauses:
            if any(lit in true for lit in clause):
                continue
            unknown = [lit for lit in clause if -lit not in true]
            if not unknown:
                return True
            if len(unknown) == 1:
                true.add(unknown[0])
        if len(true) == before:
            return False


def verify(n, clauses, proof):
    database = [frozenset(c) for c in clauses]
    lines = proof.splitlines()
    assert lines and lines[-1] == "0", "missing empty clause"
    for line in lines:
        delete = line.startswith("d ")
        row = [int(tok) for tok in line.removeprefix("d ").split()]
        assert row and row.pop() == 0 and all(0 < abs(x) <= n for x in row)
        assert len({abs(x) for x in row}) == len(row)
        if delete:
            database.remove(frozenset(row))
        else:
            assert conflict(database, [-x for x in row]), f"failed RUP step: {line}"
            database.append(frozenset(row))


def main():
    binary = str(Path(sys.argv[1]).resolve())
    for n in range(7):
        clauses = list(itertools.product(*[(x, -x) for x in range(1, n + 1)]))
        data = dimacs(n, clauses)
        with tempfile.TemporaryDirectory(dir=Path(binary).parent) as tmp:
            for i, flags in enumerate([[], ["--reduce=2"], ["--branch=fixed", "--no-minimize"]]):
                proof = Path(tmp) / f"test-{i}.drat"
                command = [binary, *flags, f"--proof={proof}"]
                result = invoke(command, data)
                assert result.returncode == 20, result
                certificate = proof.read_text()
                verify(n, clauses, certificate)
                assert invoke(command, data).returncode == 1
                assert proof.read_text() == certificate
    for option in ("--proof=", "--restart=random", "--branch=", "--phase=bad", "--reduce=-1"):
        assert invoke([binary, option], "p cnf 0 0\n").returncode == 1
    assert invoke([binary, "--engine=dpll", "--no-minimize"], data).returncode == 1
    print("PASS: 21 complete RUP replays, proof file protection and option validation")


if __name__ == "__main__":
    main()
