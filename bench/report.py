"""Score a complete audited experiment. Also export a small reproducibility bundle."""

import argparse
import csv
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from statistics import geometric_mean, mean, median

from records import DECIDED, load_models, load_run, validate_audit

PUBLIC = {"flat", "uf", "uuf", "hole"}


def group(rows, key):
    buckets = defaultdict(list)
    for row in rows:
        buckets[row[key]].append(row)
    return buckets


def penalty(row, limit):
    return float(row["wall_s"]) if row["status"] in DECIDED else 2 * limit


def summarize(rows, limit):
    instances = group(rows, "instance")
    rounds = group(rows, "repeat")
    totals = [sum(penalty(r, limit) for r in trial) for trial in rounds.values()]
    counts = Counter(r["status"] for r in rows)
    finished = [r for r in rows if r["status"] in DECIDED]
    rss = [int(r["rss_kib"]) / 1024 for r in rows]
    stable = sum(all(r["status"] in DECIDED for r in case) for case in instances.values())
    any_result = sum(any(r["status"] in DECIDED for r in case) for case in instances.values())
    return dict(
        instances=len(instances), trials=len(rows), solved=len(finished), sat=counts["SAT"],
        unsat=counts["UNSAT"], timeout=counts["TIMEOUT"], unknown=counts["UNKNOWN"],
        solved_every_round=stable, solved_at_least_once=any_result,
        par2_mean_s=mean(totals) / len(instances), par2_sum_s=mean(totals),
        par2_best_round_s=min(totals), par2_worst_round_s=max(totals),
        median_solved_s=median(float(r["wall_s"]) for r in finished) if finished else "",
        cpu_total_s=sum(float(r["user_s"]) + float(r["system_s"]) for r in rows),
        median_peak_mib=median(rss), max_peak_mib=max(rss),
    )


def pair(anchor, other, floor=0.020):
    """On jointly stable inputs, compare medians rather than cherry-picking a trial."""
    a, b = group(anchor, "instance"), group(other, "instance")
    both = only_a = only_b = neither = 0
    ratios = []
    for name in a:
        if all(r["status"] in DECIDED for r in a[name]):
            if all(r["status"] in DECIDED for r in b[name]):
                both += 1
                va = median(float(r["wall_s"]) for r in a[name])
                vb = median(float(r["wall_s"]) for r in b[name])
                if min(va, vb) >= floor:
                    ratios.append(va / vb)
            else:
                only_a += 1
        elif all(r["status"] in DECIDED for r in b[name]):
            only_b += 1
        else:
            neither += 1
    return dict(both=both, only_baseline=only_a, only_candidate=only_b, neither=neither,
                floor_s=floor, above_floor=len(ratios),
                geomean_baseline_over_candidate=geometric_mean(ratios) if ratios else "")


def write_csv(path, rows):
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 9) if isinstance(v, float) else v for k, v in row.items()})


def table(summary):
    lines = ["| Configuration | Solved trials | SAT | UNSAT | Timeouts | All rounds | Mean PAR-2 (s) | Median peak MiB | Max MiB |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in summary:
        lines.append(f"| {r['solver']} | {r['solved']}/{r['trials']} | {r['sat']} | {r['unsat']} | "
                     f"{r['timeout']} | {r['solved_every_round']}/{r['instances']} | "
                     f"{r['par2_mean_s']:.4f} | {r['median_peak_mib']:.2f} | {r['max_peak_mib']:.2f} |")
    return "\n".join(lines)


def write_reports(directory, meta, rows, proofs):
    limit = meta["wall_ms"] / 1000
    sections = {"all": rows}
    if meta["suite"] == "final":
        sections["structured"] = [r for r in rows if r["family"] not in PUBLIC]
        sections["satlib"] = [r for r in rows if r["family"] in PUBLIC]
    summary, pairs, families, cases = [], [], [], []
    text = [f"# {meta['suite'].capitalize()} measurements",
            f"Measured at revision [`{meta['git_commit'][:9]}`]"
            f"(https://github.com/PolloXDDD/K-SAT-SOLVER/commit/{meta['git_commit']}). "
            f"Each solver had {limit:g} s and {meta['address_space_mib']:,} MiB of address space per run. "
            f"There were {meta['repeats']} rounds.",
            f"All SAT witnesses passed independent clause checks. There are {len(proofs)} verified "
            f"refutations covering {len(group(proofs, 'instance'))} distinct UNSAT inputs. "
            "A proof from another solver establishes the input's status for a proofless run.",
            "Mean PAR-2 averages wall time over trials, charging twice the limit for a timeout or UNKNOWN. "
            "Lower is better. **All rounds** counts inputs solved in every repetition. "
            "Peak RSS includes timed-out processes. See [the protocol](../../docs/protocol.md)."]
    for scope, subset in sections.items():
        solvers = group(subset, "solver")
        section = [dict(scope=scope, solver=s, **summarize(rs, limit)) for s, rs in solvers.items()]
        section.sort(key=lambda r: r["par2_mean_s"])
        summary.extend(section)
        text.extend([f"## {scope.capitalize()}", table(section)])
        for base in ("vsids", "adaptive"):
            if base in solvers:
                for s, rs in sorted(solvers.items()):
                    if s != base:
                        pairs.append(dict(scope=scope, baseline=base, candidate=s,
                                          **pair(solvers[base], rs)))
    for family, subset in sorted(group(rows, "family").items()):
        for s, rs in sorted(group(subset, "solver").items()):
            families.append(dict(family=family, solver=s, **summarize(rs, limit)))
            for name, case in sorted(group(rs, "instance").items()):
                cases.append(dict(instance=name, family=family, solver=s, **summarize(case, limit)))
    write_csv(directory / "summary.csv", summary)
    write_csv(directory / "families.csv", families)
    write_csv(directory / "instances.csv", cases)
    if pairs:
        write_csv(directory / "pairs.csv", pairs)
    text.extend(["## Files",
                 "The [trial log](runs.csv) includes the exact order and time and memory observations. "
                 "See [summary](summary.csv), [family](families.csv) and [instance](instances.csv) "
                 "tables for aggregated scores. The [proof log](proofs.csv) records checker outcomes "
                 "and trace digests. [Metadata](metadata.json) records the commands and machine. "
                 "SAT witnesses are deduplicated in `models.json.gz`. Each string stores variable signs "
                 "in ID order with 1 for true, 0 for false and ? for unspecified."])
    if pairs:
        text.append("[Paired comparisons](pairs.csv) require all rounds solved for an input to count as "
                    "stable. The geometric mean divides baseline by candidate wall medians, excluding "
                    "inputs with either median below 20 ms. Values above one favor the candidate. "
                    "This secondary measure omits timeouts. PAR-2 includes them.")
    (directory / "README.md").write_text("\n\n".join(text) + "\n")
    return summary


def report(directory, export=None):
    meta, _, rows = load_run(directory)
    proofs = validate_audit(directory, rows)
    load_models(directory, rows)
    if export:
        export.mkdir(parents=True, exist_ok=True)
        (export / "inputs").mkdir(exist_ok=True)
        for file in ("inputs/manifest.json", "metadata.json", "runs.csv", "proofs.csv",
                     "models.json.gz", "audit.json"):
            shutil.copyfile(directory / file, export / file)
    summary = write_reports(export or directory, meta, rows, proofs)
    print(table([r for r in summary if r["scope"] == "all"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--export", type=Path)
    args = parser.parse_args()
    report(args.directory, args.export)
