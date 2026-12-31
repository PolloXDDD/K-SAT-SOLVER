"""Validate the completeness and internal consistency of a saved experiment."""

import csv
import gzip
import json
import math
from pathlib import Path

from checks import check_answers, check_model, digest, model_id
from runner import schedule

DECIDED = {"SAT", "UNSAT"}


def read_csv(path):
    with path.open(newline="") as source:
        return list(csv.DictReader(source))


def load_run(directory):
    directory = Path(directory)
    meta = json.loads((directory / "metadata.json").read_text())
    manifest_path = directory / "inputs/manifest.json"
    if digest(manifest_path) != meta["manifest_sha256"]:
        raise ValueError("manifest changed")
    manifest = json.loads(manifest_path.read_text())
    names = {r["instance"] for r in manifest}
    if len(names) != len(manifest) or any(Path(s).name != s for s in names):
        raise ValueError("duplicate or invalid input name")
    solvers = list(meta["solvers"])
    jobs = schedule(manifest, solvers, meta["repeats"], meta["seed"])
    rows = read_csv(directory / "runs.csv")
    if len(rows) != len(jobs):
        raise ValueError(f"expected {len(jobs)} rows, found {len(rows)}")
    check_answers(rows, manifest)
    for i, (row, (repeat, case, solver)) in enumerate(zip(rows, jobs), 1):
        if (int(row["order"]), int(row["repeat"]), row["instance"], row["family"], row["solver"]) != (
                i, repeat, case["instance"], case["family"], solver):
            raise ValueError(f"unexpected trial order at row {i}")
        status = row["status"]
        if status not in DECIDED | {"UNKNOWN", "TIMEOUT"}:
            raise ValueError(f"unexpected status at row {i}")
        if status != "TIMEOUT" and int(row["exit"]) != {"SAT": 10, "UNSAT": 20, "UNKNOWN": 0}[status]:
            raise ValueError(f"exit status mismatch at row {i}")
        if int(row["timeout"]) != int(status == "TIMEOUT"):
            raise ValueError(f"timeout flag mismatch at row {i}")
        if (status == "SAT") != bool(row["model_id"]):
            raise ValueError(f"missing or unexpected witness at row {i}")
        for k in ("wall_s", "user_s", "system_s", "rss_kib"):
            x = float(row[k])
            if not math.isfinite(x) or x < 0:
                raise ValueError(f"invalid measurement at row {i}")
        if status in DECIDED and float(row["wall_s"]) * 1000 > meta["wall_ms"]:
            raise ValueError(f"accepted an over-budget solution at row {i}")
    return meta, manifest, rows


def load_models(directory, rows):
    archive = directory / "models.json.gz"
    ids = {r["model_id"] for r in rows if r["status"] == "SAT"}
    if archive.exists():
        models = json.loads(gzip.decompress(archive.read_bytes()))
    else:
        if any(len(h) != 64 or not all(x in "0123456789abcdef" for x in h) for h in ids):
            raise ValueError("invalid model digest")
        models = {h: (directory / "models" / h).read_text() for h in ids}
    if set(models) != ids or any(model_id(m) != h or set(m) - set("01?") for h, m in models.items()):
        raise ValueError("witness archive does not match results")
    return models


def validate_witnesses(directory, inputs, manifest, rows):
    models = load_models(directory, rows)
    for entry in manifest:
        if digest(inputs / (entry["instance"] + ".cnf")) != entry["sha256"]:
            raise ValueError(f"input digest mismatch: {entry['instance']}")
    unique = {(r["instance"], r["model_id"]) for r in rows if r["status"] == "SAT"}
    for name, key in sorted(unique):
        check_model(inputs / f"{name}.cnf", models[key])
    return models


def validate_audit(directory, rows):
    audit = json.loads((directory / "audit.json").read_text())
    for file, expected in audit["digests"].items():
        if digest(directory / file) != expected:
            raise ValueError(f"audited file changed: {file}")
    proofs = read_csv(directory / "proofs.csv")
    claims = {row["instance"] for row in rows if row["status"] == "UNSAT"}
    if {row["instance"] for row in proofs} != claims:
        raise ValueError("UNSAT proof coverage mismatch")
    if any(row["result"] != "VERIFIED" or int(row["proof_bytes"]) <= 0 for row in proofs):
        raise ValueError("unverified proof")
    if len(proofs) != audit["proof_count"]:
        raise ValueError("proof count mismatch")
    return proofs
