"""Sequential, reproducible Linux benchmark with checked SAT witnesses."""

import argparse
import csv
import datetime
import json
import os
import platform
import random
import subprocess
import sys
import tempfile
from pathlib import Path

from checks import check_answers, check_model, digest, model_id, parse_output
from config import CONFIG, COUNTERS, KSAT, MEASURE, PROFILES, command
from suite import SUITES, generate

FIELDS = ("order", "repeat", "instance", "family", "solver", "status", "exit", "timeout",
          "wall_s", "user_s", "system_s", "rss_kib", "model_id", *COUNTERS)


def metadata(args, solvers, inputs):
    binaries = sorted({CONFIG[name][0] for name in solvers} | {MEASURE})

    def read(*cmd):
        try:
            return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()
        except (OSError, subprocess.CalledProcessError):
            return "unavailable"

    def setting(name):
        path = Path("/sys/fs/cgroup") / name
        return path.read_text().strip() if path.exists() else "unavailable"

    cpu = next((s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                if s.startswith("model name")), platform.machine())
    return {
        "suite": args.suite, "repeats": args.repeats, "seed": args.seed,
        "wall_ms": args.ms, "address_space_mib": args.mib, "cpu": args.cpu,
        "solvers": {name: CONFIG[name] for name in solvers}, "stats": args.stats,
        "binaries": {path: digest(path) for path in binaries},
        "manifest_sha256": digest(inputs / "manifest.json"),
        "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "git_commit": read("git", "rev-parse", "HEAD"),
        "dirty": bool(read("git", "status", "--porcelain")),
        "system": platform.system(), "kernel": platform.release(), "machine": platform.machine(),
        "processor": cpu, "python": platform.python_version(),
        "cgroup_cpu_max": setting("cpu.max"), "cgroup_memory_max": setting("memory.max"),
        "cxx": read("g++", "--version").splitlines()[0], "cc": read("gcc", "--version").splitlines()[0],
        "reference_lock": Path("bench/references.lock").read_text().splitlines(),
    }


def schedule(manifest, solvers, repeats, seed):
    rng = random.Random(seed)
    jobs = []
    for repeat in range(1, repeats + 1):
        cases = list(manifest)
        rng.shuffle(cases)
        for case in cases:
            names = list(solvers)
            rng.shuffle(names)
            for solver in names:
                jobs.append((repeat, case, solver))
    return jobs


def measure(cmd, work, ms, mib, cpu):
    stdout, stderr = work / "out", work / "err"
    raw = subprocess.check_output([MEASURE, str(ms), str(mib), str(cpu), stdout, stderr, *cmd],
                                  timeout=ms / 1000 + 30, text=True)
    details = json.loads(raw)
    if details["exit"] == 125:
        raise RuntimeError(f"measurement failed: {stderr.read_text(errors='replace')[-500:]}")
    return details


def run_one(args, solver, case, cnf, directory):
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        work = Path(tmp)
        result = work / "result"
        cmd = command(solver, cnf, result, stats=args.stats)
        row = measure(cmd, work, args.ms, args.mib, args.cpu)
        if row["timeout"]:
            return {**row, "status": "TIMEOUT"}
        if row["exit"] not in (0, 10, 20):
            error = (work / "err").read_text(errors="replace")[-500:]
            raise RuntimeError(f"{solver} crashed on {cnf} with exit {row['exit']}: {error}")
        mini = solver == "minisat"
        text = (result if mini else work / "out").read_text()
        label, model = parse_output(text, row["exit"], case["variables"], mini)
        row["status"] = label
        if label == "SAT":
            check_model(cnf, model)
            row["model_id"] = model_id(model)
            (directory / "models" / row["model_id"]).write_text(model)
        if args.stats and CONFIG[solver][0] == KSAT:
            for line in text.splitlines():
                if line.startswith("c "):
                    _, key, num = line.split()
                    if key in COUNTERS:
                        row[key] = int(num)
        return row


def run(args):
    if sys.platform != "linux":
        raise RuntimeError("the measurement supervisor requires Linux")
    solvers = args.solvers or PROFILES[args.profile]
    if len(solvers) != len(set(solvers)):
        raise ValueError("duplicate solver names")
    if min(args.repeats, args.ms, args.mib) < 1:
        raise ValueError("expected positive limits and repetitions")
    if args.cpu != -1 and args.cpu not in os.sched_getaffinity(0):
        raise ValueError("selected CPU unavailable")
    directory = args.out
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "models").mkdir(exist_ok=True)
    inputs = directory / "inputs"
    path = directory / "runs.csv"
    meta = directory / "metadata.json"
    if args.resume:
        manifest = json.loads((inputs / "manifest.json").read_text())
        before = json.loads(meta.read_text())
        now = metadata(args, solvers, inputs)
        for key in now:
            if key not in ("git_commit", "dirty", "started_utc") and before[key] != now[key]:
                raise ValueError(f"cannot combine incompatible runs: {key}")
        with path.open() as source:
            done = list(csv.DictReader(source))
    else:
        if path.exists() or meta.exists():
            raise FileExistsError(f"use a new directory or --resume for {directory}")
        manifest = generate(args.suite, inputs)
        meta.write_text(json.dumps(metadata(args, solvers, inputs), indent=2) + "\n")
        done = []
    for case in manifest:
        if digest(inputs / f"{case['instance']}.cnf") != case["sha256"]:
            raise ValueError(f"input changed: {case['instance']}")
    jobs = schedule(manifest, solvers, args.repeats, args.seed)
    known = check_answers(done, manifest)
    if len(done) > len(jobs):
        raise ValueError("unexpected extra rows")
    with path.open("a" if args.resume else "x", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=FIELDS, lineterminator="\n")
        if not args.resume:
            writer.writeheader()
        for i, (repeat, case, solver) in enumerate(jobs, 1):
            name = case["instance"]
            if i <= len(done):
                old = done[i - 1]
                if (int(old["order"]), int(old["repeat"]), old["instance"], old["solver"]) != (
                        i, repeat, name, solver):
                    raise ValueError(f"invalid previous row {i}")
                continue
            row = run_one(args, solver, case, inputs / f"{name}.cnf", directory)
            label = row["status"]
            if label in ("SAT", "UNSAT") and known.setdefault(name, label) != label:
                raise ValueError(f"wrong answer from {solver} on {name}: {label} vs {known[name]}")
            writer.writerow(dict(order=i, repeat=repeat, instance=name, family=case["family"],
                                 solver=solver, **row))
            out.flush()
            if i % len(solvers) == 0:
                print(f"{i}/{len(jobs)} complete, round {repeat}: {name}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=SUITES)
    parser.add_argument("out", type=Path, help="new output directory (normally under runs/)")
    parser.add_argument("--profile", choices=PROFILES, default="comparison")
    parser.add_argument("--solvers", choices=CONFIG, nargs="+", help="override profile")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--ms", type=int, default=5000)
    parser.add_argument("--mib", type=int, default=1024)
    parser.add_argument("--cpu", type=int, default=min(os.sched_getaffinity(0)))
    parser.add_argument("--seed", type=int, default=2024)
    parser.add_argument("--stats", action="store_true", help="include K-SAT-SOLVER counters")
    parser.add_argument("--resume", action="store_true")
    run(parser.parse_args())


if __name__ == "__main__":
    main()
