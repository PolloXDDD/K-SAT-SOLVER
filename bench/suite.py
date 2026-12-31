"""Generate one fixed suite, recording input hashes before any solver runs."""

import argparse
import hashlib
import json
import math
import random
from pathlib import Path

import satlib
from problems import mycielski, pigeonhole, progression, queens, ramsey, random_three, renumber, schur

SUITES = ("smoke", "dev", "storage", "structured", "satlib", "final")


def status(satisfiable):
    return "SAT" if satisfiable else "UNSAT"


def smoke():
    yield "php", "php-6-5", "UNSAT", pigeonhole(6, 5)
    yield "php", "php-7-7", "SAT", pigeonhole(7, 7)
    yield "queens", "queens-12", "SAT", queens(12)
    yield "queens", "toroidal-6", "UNSAT", queens(6, True)
    yield "mycielski", "mycielski-4-3", "UNSAT", mycielski(4, 3)
    yield "ramsey", "ramsey-3-3-5", "SAT", ramsey(5, 3, 3)
    yield "additive", "schur-2-5", "UNSAT", schur(5, 2)
    yield "additive", "vdw-3-8", "SAT", progression(8, 3)


def pigeons(p, h):
    name, label = f"php-{p}-{h}", status(p <= h)
    f = pigeonhole(p, h)
    yield "php", name, label, f
    yield "php", name + "-renamed", label, renumber(f, 2024)


def boards(regular, toroidal):
    for n in regular:
        yield "queens", f"queens-{n}", status(n not in (2, 3)), queens(n)
    for n in toroidal:
        yield "queens", f"toroidal-{n}", status(math.gcd(n, 6) == 1), queens(n, True)


def graphs(specs):
    for chi, colors in specs:
        yield "mycielski", f"mycielski-{chi}-{colors}", status(colors >= chi), mycielski(chi, colors)


def cliques(specs):
    thresholds = {(3, 4): 9, (3, 5): 14, (3, 6): 18, (4, 4): 18}
    for red, blue, n in specs:
        label = status(n < thresholds[red, blue])
        yield "ramsey", f"ramsey-{red}-{blue}-{n}", label, ramsey(n, red, blue)


def additive(sums, progressions):
    for colors, n in sums:
        label = status(n <= {3: 13, 4: 44}[colors])
        yield "additive", f"schur-{colors}-{n}", label, schur(n, colors)
    for k, n in progressions:
        label = status(n < {4: 35, 5: 178}[k])
        yield "additive", f"vdw-{k}-{n}", label, progression(n, k)


def development():
    for h in (7, 8, 9):
        yield from pigeons(h + 1, h)
    shuffled = pigeonhole(9, 8)
    random.Random(2024).shuffle(shuffled.clauses)
    yield "php", "php-9-8-shuffled", "UNSAT", shuffled
    yield from boards((32, 64), (8, 9))
    yield from graphs([(5, 4), (5, 5), (6, 4)])
    yield from cliques([(3, 4, 8), (3, 4, 9), (3, 5, 13)])
    yield from additive([(3, 13), (3, 14), (4, 38), (4, 41)], [(4, 34), (4, 35), (5, 135)])
    for n in (160, 200, 220, 250):
        for seed in (2024, 2025):
            yield "random", f"random-{n}-{seed}", None, random_three(n, seed)


def structured():
    for p, h in [(11, 10), (14, 13), (24, 24), (48, 48)]:
        yield from pigeons(p, h)
    yield from boards((24, 48, 72, 96), (10, 11, 12, 14))
    yield from graphs([(6, 5), (7, 5), (7, 6), (8, 4), (6, 6), (7, 7), (8, 8), (9, 9)])
    yield from cliques([(3, 5, 12), (3, 5, 14), (3, 6, 15), (3, 6, 17),
                        (3, 6, 18), (3, 6, 19), (4, 4, 17), (4, 4, 18)])
    yield from additive([(4, n) for n in (43, 44, 45, 46)], [(5, n) for n in (165, 177, 178, 179)])


def all_cases(suite):
    if suite == "smoke":
        yield from smoke()
    if suite == "dev":
        yield from development()
    if suite == "storage":
        yield from boards((20, 36, 52, 68, 84, 100), ())
    if suite in ("structured", "final"):
        yield from structured()
    if suite in ("satlib", "final"):
        yield from satlib.instances()


def generate(suite, directory):
    directory.mkdir(exist_ok=True, parents=True)
    rows, names = [], set()
    for family, name, expected, problem in all_cases(suite):
        if name in names:
            raise ValueError(f"duplicate instance {name}")
        names.add(name)
        data = problem.encode()
        row = dict(instance=name, family=family, expected=expected, variables=problem.variables,
                   clauses=len(problem.clauses), sha256=hashlib.sha256(data).hexdigest())
        (directory / f"{name}.cnf").write_bytes(data)
        rows.append(row)
    (directory / "manifest.json").write_text(json.dumps(rows, indent=2) + "\n")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=SUITES)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    folder = args.out or Path("runs") / args.suite / "inputs"
    manifest = generate(args.suite, folder)
    print(f"Wrote {len(manifest)} {args.suite} instances and manifest to {folder}")
