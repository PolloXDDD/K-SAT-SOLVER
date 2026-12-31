"""Exercise the Linux supervisor with known statuses, time and memory loads."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path


def trial(directory, command, ms=3000, mib=256):
    cpu = min(os.sched_getaffinity(0))
    out, err = Path(directory) / "out", Path(directory) / "err"
    raw = subprocess.check_output(
        ["build/measure", str(ms), str(mib), str(cpu), out, err, *command], timeout=10
    )
    return json.loads(raw), out.read_text(), err.read_text()


with tempfile.TemporaryDirectory(dir="build") as work:
    sat, model, _ = trial(work, ["build/ksat", "examples/sat.cnf"])
    assert sat["exit"] == 10 and not sat["timeout"] and "s SATISFIABLE" in model
    unsat, answer, _ = trial(work, ["build/ksat", "examples/unsat.cnf"])
    assert unsat["exit"] == 20 and "s UNSATISFIABLE" in answer
    timed, _, _ = trial(work, [sys.executable, "-c", "while True: pass"], ms=30)
    assert timed["timeout"] and timed["exit"] == -9 and timed["wall_s"] >= 0.03
    memory, _, _ = trial(work, [sys.executable, "-c", "a=bytearray(32*1024*1024)"])
    assert memory["exit"] == 0 and memory["rss_kib"] >= 32000
    limited, _, err = trial(work, [sys.executable, "-c", "a=bytearray(512*1024*1024)"])
    assert limited["exit"] != 0 and "MemoryError" in err
    print("PASS: statuses, wall cutoff, child peak RSS and address space limit")
