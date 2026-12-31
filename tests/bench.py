"""Offline self-tests for benchmark integrity, encodings and answer checking."""

import itertools
import tempfile
from pathlib import Path

from checks import check_answers, check_model, parse_output
from problems import mycielski, pigeonhole, progression, queens, ramsey, renumber, schur
from runner import schedule
from satlib import normalize
from suite import smoke


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError(f"invalid input accepted by {fn.__name__}")


def count_models(formula):
    total = 0
    for signs in itertools.product((-1, 1), repeat=formula.variables):
        true = {i * sign for i, sign in enumerate(signs, 1)}
        if all(any(x in true for x in clause) for clause in formula.clauses):
            total += 1
    return total


def main():
    for problem, expected in (
        (pigeonhole(2, 3), 6), (pigeonhole(3, 2), 0), (queens(4), 2),
        (queens(4, True), 0), (mycielski(3, 2), 0), (mycielski(3, 3), 30),
        (ramsey(5, 3, 3), 12), (ramsey(6, 3, 3), 0), (schur(4, 2), 2),
        (schur(5, 2), 0), (progression(8, 3), 6), (progression(9, 3), 0),
    ):
        assert count_models(problem) == expected, (problem, expected)
        assert count_models(renumber(problem, 73)) == expected
    assert normalize(b"c legacy\np cnf 2 1\n -1\n2 0\n%\n0\n").clauses == [(-1, 2)]
    reject(normalize, b"p cnf 1 1\n-1 0\n%\n1\n")
    reject(normalize, b"p cnf 2 2\n-1 0\n")
    good = "s SATISFIABLE\nv 1 0\n"
    assert parse_output(good, 10, 2) == ("SAT", "1?")
    assert parse_output("SAT\n1 -2 0\n", 10, 2, True) == ("SAT", "10")
    assert parse_output("s UNKNOWN\n", 0, 2) == ("UNKNOWN", "")
    for bad in ("", good * 2, "s SATISFIABLE", good + "v 2 0", good.replace("1 0", "1 -1 0"),
                good.replace("1 0", "3 0"), "s UNSATISFIABLE\nv 0", good + "extra output"):
        reject(parse_output, bad, 20 if "UNSAT" in bad else 10, 2)
    reject(parse_output, good, 20, 2)
    with tempfile.TemporaryDirectory(dir="build") as tmp:
        cnf = Path(tmp) / "formula.cnf"
        cnf.write_text("p cnf 2 2\n1 2 0\n1 -2 0\n")
        check_model(cnf, "1?")
        reject(check_model, cnf, "0?")
        reject(check_model, cnf, "00")
    manifest = [dict(instance=name, expected=label) for _, name, label, _ in smoke()]
    reject(check_answers, [dict(instance="php-6-5", status="SAT", solver="mock")], manifest)
    names = ["input", "ranked", "adaptive"]
    jobs = schedule(manifest, names, 3, 2024)
    assert jobs == schedule(manifest, names, 3, 2024)
    assert len({(r, e["instance"], s) for r, e, s in jobs}) == len(jobs) == 72
    print("PASS: model counts, SATLIB normalization, answer rejection and schedule")


if __name__ == "__main__":
    main()
