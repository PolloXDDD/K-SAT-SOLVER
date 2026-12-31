"""Produce a self-contained interactive report from an audited benchmark bundle."""

import argparse
import json
from pathlib import Path

from figures import COLORS, FAMILIES, NAMES
from records import load_models, load_run, validate_audit

ASSETS = Path(__file__).with_name("viewer")


def payload(directory):
    meta, manifest, rows = load_run(directory)
    proofs = validate_audit(directory, rows)
    load_models(directory, rows)
    solvers = list(meta["solvers"])
    labels = [{"id": name, "name": NAMES[name], "color": COLORS.get(name, "#667892")}
              for name in solvers]
    cases = {entry["instance"]: {
        "name": entry["instance"], "family": entry["family"], "expected": entry["expected"],
        "n": entry["variables"], "m": entry["clauses"], "proofs": [],
        "runs": [[] for _ in solvers],
    } for entry in manifest}
    for row in proofs:
        cases[row["instance"]]["proofs"].append(row["solver"])
    for row in rows:
        case = cases[row["instance"]]
        if not case["expected"] and row["status"] in ("SAT", "UNSAT"):
            case["expected"] = row["status"]
        i = solvers.index(row["solver"])
        case["runs"][i].append([row["status"], float(row["wall_s"]), int(row["rss_kib"]),
                                round(float(row["user_s"]) + float(row["system_s"]), 6)])
    return {"suite": meta["suite"], "repeats": meta["repeats"], "limit": meta["wall_ms"] / 1000,
            "memory": meta["address_space_mib"], "revision": meta["git_commit"],
            "processor": meta["processor"], "families": FAMILIES,
            "solvers": labels, "cases": list(cases.values())}


def build(directory, output):
    data = json.dumps(payload(directory), separators=(",", ":"), ensure_ascii=True)
    template = (ASSETS / "index.html").read_text()
    content = template.replace("/*STYLE*/", (ASSETS / "style.css").read_text())
    content = content.replace("/*SCRIPT*/", (ASSETS / "viewer.js").read_text())
    content = content.replace("/*RESULTS*/", data.replace("<", "\\u003c"))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    print(f"Wrote {output} ({output.stat().st_size:,} bytes)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--out", type=Path, default=Path("build/experiment.html"))
    args = parser.parse_args()
    build(args.bundle, args.out)
