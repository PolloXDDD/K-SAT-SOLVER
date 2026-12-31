"""Compare flat and nested input storage without changing any search policy."""

import subprocess
import tempfile
from pathlib import Path

from config import KSAT, VECTOR
from problems import pigeonhole, queens, random_three, ramsey
from suite import smoke


def result(binary, flags, data):
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        path = Path(tmp) / "proof.drat"
        proof = [] if "--engine=dpll" in flags else [f"--proof={path}"]
        cmd = [binary, *flags, "--stats", "--conflicts=5000", *proof]
        run = subprocess.run(cmd, input=data, capture_output=True, timeout=30)
        assert run.returncode in (0, 10, 20), run.stderr
        return run.returncode, run.stdout, path.read_bytes() if path.exists() else b""


def main():
    cases = [cnf.encode() for _, _, _, cnf in smoke()]
    cases += [x.encode() for x in (pigeonhole(8, 7), queens(18), ramsey(9, 3, 4),
                                    random_three(135, 2024))]
    cases += [b"p cnf 0 0\n", b"p cnf 0 1\n0\n",
              b"p cnf 4 3\n1 -1 2 0\n-3 -3 0\n3 4 0\n"]
    checks = 0
    for data in cases:
        for flags in ([], ["--branch=adaptive"], ["--branch=auto"], ["--engine=dpll"]):
            assert result(KSAT, flags, data) == result(VECTOR, flags, data)
            checks += 1
    print(f"PASS: {checks} matching statuses, output, counters and traces across layouts")


if __name__ == "__main__":
    main()
