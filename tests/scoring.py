"""Deterministic score checks, including incomplete and contradictory evidence."""

import json
import shutil
import tempfile
from pathlib import Path

from audit import plan
from diagnostics import metrics
from records import load_run
from report import pair, summarize


def row(name, solver, repeat, status, seconds):
    return dict(instance=name, solver=solver, repeat=repeat, status=status, wall_s=seconds,
                user_s=0.1, system_s=0.01, rss_kib=2048)


def main():
    sample = [row("a", "vsids", 1, "SAT", 1), row("b", "vsids", 1, "TIMEOUT", 5.1),
              row("a", "vsids", 2, "SAT", 3), row("b", "vsids", 2, "UNSAT", 2)]
    for i, record in enumerate(sample):
        record.update(order=i, family=record["instance"])
    complete = metrics(sample, 5)
    assert (complete["stable_solved"], complete["mixed"], complete["always_unsolved"]) == (1, 1, 0)
    assert complete["par2_mean_s"] == complete["family_mean_par2_s"] == 4
    rescored = metrics(sample, 1)
    assert rescored["solved"] == 1 and rescored["par2_mean_s"] == 1.75
    totals = summarize(sample, 5)
    assert totals["par2_sum_s"] == 8 and totals["par2_mean_s"] == 4
    assert totals["solved_every_round"] == 1 and totals["solved_at_least_once"] == 2
    assert totals["median_solved_s"] == 2 and totals["max_peak_mib"] == 2
    candidate = [row("a", "adaptive", 1, "SAT", 1), row("b", "adaptive", 1, "UNSAT", 0.5)]
    paired = pair(sample, candidate)
    assert paired["both"] == 1 and paired["only_candidate"] == 1
    assert paired["geomean_baseline_over_candidate"] == 2
    other = [row("b", "kissat", 1, "UNSAT", 0.1), row("c", "minisat", 1, "UNSAT", 0.2)]
    cases = sample + candidate + other
    assert list(plan(cases, "case")) == [("b", "adaptive"), ("c", "cadical")]
    assert len(list(plan(cases, "ksat"))) == 3
    assert len(list(plan(cases, "full"))) == 4
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        directory = Path(tmp)
        (directory / "inputs").mkdir()
        source = Path("examples/sat.cnf")
        shutil.copy(source, directory / "inputs/manifest.json")
        (directory / "metadata.json").write_text(json.dumps({"manifest_sha256": "bad"}))
        try:
            load_run(directory)
        except ValueError as error:
            assert "manifest changed" in str(error)
        else:
            raise AssertionError("modified manifest accepted")
    print("PASS: PAR-2, paired timings, proof coverage and manifest checks")


if __name__ == "__main__":
    main()
