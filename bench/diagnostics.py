"""Sensitivity checks for an audited run. No additional solver invocations."""

import argparse
from pathlib import Path
from statistics import mean

from records import DECIDED, load_run, validate_audit
from report import group, write_csv


def metrics(rows, cutoff):
    cases = group(rows, "instance")
    completed = {r["order"] for r in rows
                 if r["status"] in DECIDED and float(r["wall_s"]) <= cutoff}

    def cost(r):
        return float(r["wall_s"]) if r["order"] in completed else 2 * cutoff

    counts = [sum(r["order"] in completed for r in case) for case in cases.values()]
    trials = len(group(rows, "repeat"))
    family_scores = [mean(cost(r) for r in family) for family in group(rows, "family").values()]
    per_round = [sum(r["order"] in completed for r in trial) for trial in group(rows, "repeat").values()]
    return dict(limit_s=cutoff, inputs=len(cases), trials=len(rows), solved=len(completed),
                min_round_solved=min(per_round), max_round_solved=max(per_round),
                stable_solved=counts.count(trials), always_unsolved=counts.count(0),
                mixed=sum(0 < n < trials for n in counts),
                par2_mean_s=mean(map(cost, rows)), family_mean_par2_s=mean(family_scores))


def sensitivity(meta, manifest, rows):
    labels = {r["instance"]: r["expected"] for r in manifest}
    for row in rows:
        if row["status"] in DECIDED:
            labels[row["instance"]] = row["status"]
    limit = meta["wall_ms"] / 1000
    cutoffs = sorted({limit} | {v for v in (0.1, 0.5, 1, 2) if v < limit})
    data = []
    for label in ("all", "SAT", "UNSAT"):
        selected = [r for r in rows if label == "all" or labels[r["instance"]] == label]
        for cutoff in cutoffs:
            for solver, trial in sorted(group(selected, "solver").items()):
                data.append(dict(answer=label, solver=solver, **metrics(trial, cutoff)))
    return data


def diagnose(directory):
    meta, manifest, rows = load_run(directory)
    validate_audit(directory, rows)
    data = sensitivity(meta, manifest, rows)
    limit = meta["wall_ms"] / 1000
    write_csv(directory / "sensitivity.csv", data)
    observed = [r for r in data if r["answer"] == "all" and r["limit_s"] == limit]
    for r in sorted(observed, key=lambda record: record["par2_mean_s"]):
        print(f"{r['solver']:15} {r['stable_solved']:4} always solved, {r['mixed']:4} mixed, "
              f"{r['always_unsolved']:4} never solved, PAR-2 {r['par2_mean_s']:.4f} s, "
              f"equal-family {r['family_mean_par2_s']:.4f} s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    diagnose(parser.parse_args().bundle)
