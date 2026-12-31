"""A bijection of variable names should preserve the whole ranked proof."""

import random
import subprocess
import sys
import tempfile
from pathlib import Path

from problems import pigeonhole, renumber, ramsey


def solve(cnf, policy):
    with tempfile.TemporaryDirectory(dir=binary.parent) as tmp:
        path = Path(tmp) / "test.drat"
        result = subprocess.run([binary, "--stats", f"--branch={policy}", f"--proof={path}"],
                                input=cnf.encode(), capture_output=True, timeout=60)
        assert result.returncode == 20, result
        stats = {row.split()[1]: int(row.split()[2]) for row in result.stdout.decode().splitlines()
                 if row.startswith("c ")}
        return stats, path.read_text()


def restore(proof, inverse):
    def token(word):
        if word in ("d", "0"):
            return word
        x = int(word)
        return str(inverse[x] if x > 0 else -inverse[-x])

    return "\n".join(" ".join(token(word) for word in line.split()) for line in proof.splitlines()) + "\n"


if __name__ == "__main__":
    binary = Path(sys.argv[1]).resolve()
    original = pigeonhole(8, 7)
    for mode in ("ranked", "input", "alternate", "adaptive", "auto"):
        counts, trace = solve(original, mode)
        if mode in ("alternate", "adaptive", "auto"):
            assert counts["switches"] and 0 < counts["input_decisions"] < counts["decisions"]
        for seed in (17, 2024, 987654):
            mapping = list(range(1, original.variables + 1))
            random.Random(seed).shuffle(mapping)
            inverse = {v: i for i, v in enumerate(mapping, 1)}
            renamed, proof = solve(renumber(original, seed), mode)
            assert renamed == counts, (mode, counts, renamed)
            assert restore(proof, inverse) == trace, mode
    assert solve(original, "auto") == solve(original, "adaptive")
    sparse = ramsey(9, 3, 4)
    assert solve(sparse, "auto") == solve(sparse, "ranked")
    print("PASS: 15 identical renamed traces and both auto selection paths")
