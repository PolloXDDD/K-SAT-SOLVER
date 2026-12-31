"""Deterministic DIMACS encodings of finite combinatorial problems."""

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from typing import Iterable


@dataclass
class CNF:
    variables: int
    clauses: list[tuple[int, ...]] = field(default_factory=list)

    def add(self, *literals: int) -> None:
        self.clauses.append(literals)

    def at_most_one(self, literals: Iterable[int]) -> None:
        for x, y in combinations(literals, 2):
            self.add(-x, -y)

    def exactly_one(self, literals: Iterable[int]) -> None:
        group = tuple(literals)
        self.add(*group)
        self.at_most_one(group)

    def encode(self) -> bytes:
        header = f"p cnf {self.variables} {len(self.clauses)}\n"
        return (header + "".join(
            " ".join(map(str, (*clause, 0))) + "\n" for clause in self.clauses
        )).encode("ascii")


def pigeonhole(pigeons: int, holes: int) -> CNF:
    """Inject pigeons into distinct holes."""
    cnf = CNF(pigeons * holes)
    for i in range(pigeons):
        cnf.exactly_one(i * holes + j + 1 for j in range(holes))
    for j in range(holes):
        cnf.at_most_one(i * holes + j + 1 for i in range(pigeons))
    return cnf


def queens(n: int) -> CNF:
    """Place n non-attacking queens on an n by n board."""
    cnf = CNF(n * n)
    lines = defaultdict(list)
    for row in range(n):
        cnf.exactly_one(row * n + col + 1 for col in range(n))
        for col in range(n):
            v = row * n + col + 1
            lines["column", col].append(v)
            lines["sum", row + col].append(v)
            lines["difference", row - col].append(v)
    for line in lines.values():
        cnf.at_most_one(line)
    return cnf
