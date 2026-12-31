"""Check a published bundle without trusting the previously generated tables."""

import argparse
import json
import tempfile
from pathlib import Path

from audit import plan, verify_one
from config import CONFIG, project
from diagnostics import sensitivity
from records import load_run, validate_audit, validate_witnesses
from report import write_csv, write_reports
from suite import generate


def replay(args):
    bundle = args.bundle
    meta, manifest, rows = load_run(bundle)
    proofs = validate_audit(bundle, rows)
    mode = json.loads((bundle / "audit.json").read_text())["mode"]
    if list(plan(rows, mode)) != [(p["instance"], p["solver"]) for p in proofs]:
        raise ValueError("certificate producers do not match the verification plan")
    for name, cmd in meta["solvers"].items():
        if CONFIG[name] != cmd:
            raise ValueError(f"changed configuration for {name}")
    for key in ("suite", "repeats", "wall_ms", "seed"):
        print(f"{key}={meta[key]}")
    with tempfile.TemporaryDirectory(dir=Path("build")) as tmp:
        work = Path(tmp)
        inputs = work / "inputs"
        regenerated = generate(meta["suite"], inputs)
        if manifest != regenerated:
            raise ValueError("regenerated input manifest differs from the published one")
        models = validate_witnesses(bundle, inputs, manifest, rows)
        print(f"PASS: {len(manifest)} inputs, {len(rows)} trials and {len(models)} distinct models")
        write_reports(work, meta, rows, proofs)
        if (bundle / "sensitivity.csv").exists():
            write_csv(work / "sensitivity.csv", sensitivity(meta, manifest, rows))
        for table in work.glob("*.csv"):
            if table.read_bytes() != (bundle / table.name).read_bytes():
                raise ValueError(f"recomputed table mismatch: {table.name}")
        print("PASS: certificate coverage and aggregate tables")
        if args.proofs == "none":
            print("Proof replay skipped. Use --proofs all to regenerate and check traces.")
            return
        sizes = {r["instance"]: r["variables"] for r in manifest}
        args.directory = work
        args.keep = False
        for row in proofs:
            solver, name = row["solver"], row["instance"]
            if args.proofs == "ksat" and not project(solver):
                continue
            regenerated = verify_one(args, inputs, name, solver, sizes[name])
            same = regenerated["proof_sha256"] == row["proof_sha256"]
            suffix = "identical" if same else "different verified trace"
            print(f"PASS: {solver} on {name}, {suffix}", flush=True)
            if not same and args.identical:
                raise ValueError("non-identical trace with --identical")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--proofs", choices=["none", "ksat", "all"], default="none")
    parser.add_argument("--cpu", type=int, default=-1)
    parser.add_argument("--mib", type=int, default=3072)
    parser.add_argument("--solve-ms", type=int, default=120000)
    parser.add_argument("--check-ms", type=int, default=600000)
    parser.add_argument("--identical", action="store_true", help="also require identical proof bytes")
    Path("build").mkdir(exist_ok=True)
    replay(parser.parse_args())
