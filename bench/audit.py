"""Recheck SAT models and independently certify UNSAT inputs outside timed runs."""

import argparse
import csv
import gzip
import json
import shutil
import statistics
import tempfile
from collections import defaultdict
from pathlib import Path

from checks import digest, parse_output
from config import CONFIG, DEPS, KSAT, MEASURE, command
from records import load_run, read_csv, validate_audit, validate_witnesses
from runner import measure

DRAT = DEPS / "drat-trim"
LRAT = DEPS / "lrat-check"
FIELDS = ("instance", "solver", "result", "proof_bytes", "proof_sha256", "lrat_sha256",
          "producer_s", "drat_s", "lrat_s")


def plan(rows, mode):
    """Choose producers using completed timings. Never interpret timeout as UNSAT."""
    cases = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if r["status"] == "UNSAT":
            cases[r["instance"]][r["solver"]].append(float(r["wall_s"]))
    for name, timings in sorted(cases.items()):
        capable = [s for s in timings if s not in ("minisat", "dpll")]
        capable.sort(key=lambda s: (statistics.median(timings[s]), s))
        own = [s for s in capable if CONFIG[s][0] == KSAT]
        if mode == "full":
            chosen = capable
        elif mode == "ksat":
            chosen = own or capable[:1]
        else:
            chosen = (own or capable)[:1]
        # A proofless solver may have been the only one to finish in time.
        for solver in chosen or ["cadical"]:
            yield name, solver


def verification(cmd, work, args, success):
    data = measure(list(map(str, cmd)), work, args.check_ms, args.mib, args.cpu)
    output = (work / "out").read_text(errors="replace") + (work / "err").read_text(errors="replace")
    if data["timeout"] or data["exit"] != 0 or success not in map(str.strip, output.splitlines()):
        raise RuntimeError(f"verification failed for {cmd}: {data}\n{output[-1200:]}")
    return data["wall_s"]


def verify_one(args, source, name, solver, n):
    cnf = source / f"{name}.cnf"
    own = CONFIG[solver][0] == KSAT
    with tempfile.TemporaryDirectory(dir=args.directory) as tmp:
        work = Path(tmp)
        proof, lrat = work / "proof.drat", work / "proof.lrat"
        cmd = command(solver, cnf, None, proof=proof)
        data = measure(cmd, work, args.solve_ms, args.mib, args.cpu)
        if data["timeout"] or data["exit"] != 20:
            raise RuntimeError(f"proof run failed for {name} with {solver}: {data}")
        parse_output((work / "out").read_text(), data["exit"], n)
        size = proof.stat().st_size
        if not size:
            raise RuntimeError(f"empty proof from {solver} on {name}")
        drat = [DRAT, cnf, proof]
        if own:
            drat.extend(["-U", "-L", lrat])
        elapsed = verification(drat, work, args, "s VERIFIED")
        replay = verification([LRAT, cnf, lrat], work, args, "c VERIFIED") if own else ""
        row = dict(instance=name, solver=solver, result="VERIFIED", proof_bytes=size,
                   proof_sha256=digest(proof), lrat_sha256=digest(lrat) if own else "",
                   producer_s=data["wall_s"], drat_s=elapsed, lrat_s=replay)
        if args.keep:
            saved = args.directory / "proofs"
            saved.mkdir(exist_ok=True)
            shutil.copyfile(proof, saved / f"{name}.{solver}.drat")
        return row


def audit(args):
    root = args.directory
    meta, manifest, rows = load_run(root)
    source = root / "inputs"
    sizes = {e["instance"]: e["variables"] for e in manifest}
    jobs = list(plan(rows, args.mode))
    if args.cpu is None:
        args.cpu = meta["cpu"]
    for name, cmd in meta["solvers"].items():
        if CONFIG[name] != cmd:
            raise ValueError(f"configuration changed for {name}")
    for binary, expected in meta["binaries"].items():
        if digest(binary) != expected:
            raise ValueError(f"binary changed since timing: {binary}")
    print("Validating stored SAT witnesses and input hashes", flush=True)
    models = validate_witnesses(root, source, manifest, rows)
    packed = json.dumps(models, sort_keys=True, separators=(",", ":")).encode("ascii")
    (root / "models.json.gz").write_bytes(gzip.compress(packed, mtime=0))
    path = root / "proofs.csv"
    binaries = {str(DRAT), str(LRAT), MEASURE} | {CONFIG[s][0] for _, s in jobs}
    checks = {"mode": args.mode, "producer_ms": args.solve_ms, "checker_ms": args.check_ms,
              "address_space_mib": args.mib, "cpu": args.cpu,
              "binaries": {b: digest(b) for b in sorted(binaries)}}
    settings = root / "audit-plan.json"
    if args.resume:
        previous = read_csv(path)
        if json.loads(settings.read_text()) != checks:
            raise ValueError("incompatible audit plan")
    else:
        if path.exists():
            raise FileExistsError("proof log exists, use --resume")
        settings.write_text(json.dumps(checks, indent=2) + "\n")
        previous = []
    if [(r["instance"], r["solver"]) for r in previous] != jobs[:len(previous)]:
        raise ValueError("invalid previous audit order")
    with path.open("a" if args.resume else "x", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        if not args.resume:
            writer.writeheader()
        for i, (name, solver) in enumerate(jobs, 1):
            if i <= len(previous):
                continue
            row = verify_one(args, source, name, solver, sizes[name])
            writer.writerow(row)
            stream.flush()
            print(f"{i}/{len(jobs)} verified {name} ({solver})", flush=True)
    checked = ["metadata.json", "inputs/manifest.json", "runs.csv", "models.json.gz", "proofs.csv"]
    checks.update(digests={file: digest(root / file) for file in checked},
                  proof_count=len(jobs), distinct_models=len(models))
    (root / "audit.json").write_text(json.dumps(checks, indent=2) + "\n")
    validate_audit(root, rows)
    print(f"PASS: {len(models)} distinct models, {len(jobs)} verified proofs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--mode", choices=["case", "ksat", "full"], default="case",
                        help="one proof per input, all K-SAT configurations, or all capable solvers")
    parser.add_argument("--cpu", type=int)
    parser.add_argument("--mib", type=int, default=3072)
    parser.add_argument("--solve-ms", type=int, default=120000)
    parser.add_argument("--check-ms", type=int, default=600000)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--keep", action="store_true", help="retain large proof files")
    audit(parser.parse_args())
