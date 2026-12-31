"""Strict result parsing and model validation, independent of the C++ code."""

import hashlib
from pathlib import Path


def digest(path):
    with Path(path).open("rb") as source:
        checksum = hashlib.sha256()
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            checksum.update(chunk)
        return checksum.hexdigest()


def parse_output(text, code, n, mini=False):
    """Accept partial models only if the subsequent clause check succeeds."""
    lines = text.strip().splitlines()
    if mini:
        if not lines or lines[0] not in ("SAT", "UNSAT", "INDET"):
            raise ValueError("missing MiniSAT result")
        label = {"INDET": "UNKNOWN"}.get(lines[0], lines[0])
        values = lines[1:]
    else:
        lines = [line.strip() for line in lines if line.strip() and not line.startswith("c")]
        answers = [line for line in lines if line.startswith("s ")]
        if len(answers) != 1:
            raise ValueError("expected exactly one solution line")
        label = {"s SATISFIABLE": "SAT", "s UNSATISFIABLE": "UNSAT",
                 "s UNKNOWN": "UNKNOWN"}.get(answers[0])
        if not label or any(not line.startswith(("s ", "v ")) for line in lines):
            raise ValueError("unexpected solver output")
        if any(len(line) > 4096 for line in lines):
            raise ValueError("long model line")
        values = [line[2:] for line in lines if line.startswith("v ")]
    if code != {"SAT": 10, "UNSAT": 20, "UNKNOWN": 0}[label]:
        raise ValueError(f"exit {code} disagrees with {label}")
    if label != "SAT":
        if values:
            raise ValueError("model supplied for a non-SAT result")
        return label, ""
    literals = [int(token) for line in values for token in line.split()]
    if not literals or literals.pop() != 0:
        raise ValueError("missing model terminator")
    assignment = ["?"] * n
    for lit in literals:
        if not 1 <= abs(lit) <= n:
            raise ValueError("out-of-range variable or internal terminator")
        index = abs(lit) - 1
        sign = "1" if lit > 0 else "0"
        if assignment[index] not in ("?", sign):
            raise ValueError("contradictory model")
        assignment[index] = sign
    return label, "".join(assignment)


def check_model(path, model):
    """Validate every clause of a canonical benchmark CNF, one clause per line."""
    with Path(path).open("rb") as cnf:
        p, kind, variables, count = cnf.readline().split()
        if (p, kind) != (b"p", b"cnf") or int(variables) != len(model):
            raise ValueError("bad header or model length")
        read = 0
        for read, line in enumerate(cnf, 1):
            clause = list(map(int, line.split()))
            if not clause or clause.pop() != 0:
                raise ValueError(f"malformed benchmark clause {read}")
            for lit in clause:
                if lit and model[abs(lit) - 1] == ("1" if lit > 0 else "0"):
                    break
            else:
                raise ValueError(f"model misses clause {read}")
        if read != int(count):
            raise ValueError("clause count mismatch")


def model_id(model):
    return hashlib.sha256(model.encode("ascii")).hexdigest()


def check_answers(rows, manifest):
    """Reject contradictory claims and deviations from known answers."""
    known = {entry["instance"]: entry["expected"] for entry in manifest if entry["expected"]}
    for row in rows:
        status, name = row["status"], row["instance"]
        if status in ("SAT", "UNSAT") and known.setdefault(name, status) != status:
            raise ValueError(f"{row['solver']} contradicts {known[name]} on {name}")
    return known
