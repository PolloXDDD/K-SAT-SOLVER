"""Retrieve checksummed UBC SATLIB archives and normalize DIMACS syntax."""

import hashlib
import tarfile
import urllib.request
from pathlib import Path

from problems import CNF

BASE = "https://www.cs.ubc.ca/~hoos/SATLIB/Benchmarks/SAT/"
ARCHIVES = (
    ("GCP/flat200-479", "a27f57132377dc6be4fd11a938c78e6ec245e65fb33fa7a86579ef986c7c242b",
     "flat", "SAT", 100),
    ("RND3SAT/uf250-1065", "ebe9b90d674bfd4d3cc76ed048f144e2728b1758cb8aac157c7ce38bb1d1931d",
     "uf", "SAT", 100),
    ("RND3SAT/uuf250-1065", "1b6d59619e3c805947c5602703ff3190dfbfeff55d6cb62187838668b0fd4126",
     "uuf", "UNSAT", 100),
    ("DIMACS/PHOLE/pigeon-hole", "092c4682d1a9d25451e8661af0afa3635943173b07164db495f4f0e11e806ee0",
     "hole", "UNSAT", 5),
)


def cached(archive, digest, directory):
    directory.mkdir(parents=True, exist_ok=True)
    filename = archive + ".tar.gz"
    path = directory / Path(filename).name
    if path.exists():
        data = path.read_bytes()
    else:
        with urllib.request.urlopen(BASE + filename, timeout=90) as response:
            data = response.read(4 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"SATLIB archive checksum mismatch for {filename}")
    if not path.exists():
        path.write_bytes(data)
    return path


def normalize(data):
    """Drop comments, join multiline clauses and check the legacy % trailer."""
    lines = [s.strip() for s in data.decode("ascii").splitlines() if s.strip()]
    lines = [s for s in lines if not s.startswith("c")]
    if "%" in lines:
        end = lines.index("%")
        if lines[end:] != ["%", "0"]:
            raise ValueError("invalid SATLIB trailer")
        lines = lines[:end]
    p, kind, variables, count = lines[0].split()
    if (p, kind) != ("p", "cnf"):
        raise ValueError("missing SATLIB DIMACS header")
    f = CNF(int(variables))
    clause = []
    for line in lines[1:]:
        for lit in map(int, line.split()):
            if not lit:
                f.add(*clause)
                clause.clear()
            elif abs(lit) > f.variables:
                raise ValueError("SATLIB literal outside variable range")
            else:
                clause.append(lit)
    if clause or len(f.clauses) != int(count):
        raise ValueError("SATLIB clause count mismatch")
    return f


def instances(directory=Path(".deps/satlib")):
    for archive, digest, family, expected, count in ARCHIVES:
        path = cached(archive, digest, directory)
        with tarfile.open(path, "r:gz") as source:
            members = sorted((m for m in source if m.isfile() and m.name.endswith(".cnf")),
                             key=lambda m: m.name)
            if len(members) != count:
                raise ValueError(f"unexpected file count for {path}")
            for member in members:
                data = source.extractfile(member).read()
                yield family, Path(member.name).stem, expected, normalize(data)
