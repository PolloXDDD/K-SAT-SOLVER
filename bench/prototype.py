"""Small, end-to-end DPLL pilot. Run from the project root."""

import statistics
import subprocess
import time

from problems import pigeonhole, queens


def sample(name, problem, status):
    data = problem.encode()
    durations = []
    for _ in range(5):
        start = time.perf_counter()
        run = subprocess.run(["build/ksat", "--engine=dpll", "--stats"], input=data, capture_output=True, timeout=30)
        durations.append(1000 * (time.perf_counter() - start))
        if run.returncode != status:
            raise RuntimeError(f"unexpected answer on {name}: {run}")
        stats = {line.split()[1]: int(line.split()[2]) for line in run.stdout.decode().splitlines()
                 if line.startswith("c ")}
    print(f"{name},{problem.variables},{len(problem.clauses)},{stats['decisions']},"
          f"{stats['conflicts']},{statistics.median(durations):.3f}", flush=True)


if __name__ == "__main__":
    print("instance,variables,clauses,decisions,conflicts,median_ms")
    for size in (4, 8, 12):
        sample(f"queens-{size}", queens(size), 10)
    for size in (5, 6, 7, 8):
        sample(f"php-{size+1}-{size}", pigeonhole(size+1, size), 20)
