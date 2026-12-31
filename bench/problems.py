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


def queens(n: int, toroidal: bool = False) -> CNF:
    """Place n non-attacking queens, optionally wrapping the diagonals."""
    cnf = CNF(n * n)
    lines = defaultdict(list)
    for row in range(n):
        cnf.exactly_one(row * n + col + 1 for col in range(n))
        for col in range(n):
            v = row * n + col + 1
            lines["column", col].append(v)
            lines["sum", (row + col) % n if toroidal else row + col].append(v)
            lines["difference", (row - col) % n if toroidal else row - col].append(v)
    for line in lines.values():
        cnf.at_most_one(line)
    return cnf


def mycielski(chi: int, colors: int) -> CNF:
    """Color the triangle-free Mycielski graph with chromatic number chi."""
    vertices, edges = 2, [(0, 1)]
    for _ in range(2, chi):
        n = vertices
        edges = (edges + [(u, n + v) for u, v in edges] + [(v, n + u) for u, v in edges]
                 + [(n + v, 2 * n) for v in range(n)])
        vertices = 2 * n + 1
    cnf = CNF(vertices * colors)
    for v in range(vertices):
        cnf.exactly_one(v * colors + c + 1 for c in range(colors))
    for u, v in edges:
        for c in range(1, colors + 1):
            cnf.add(-(u * colors + c), -(v * colors + c))
    return cnf


def ramsey(n: int, red: int, blue: int) -> CNF:
    """Two-color the edges of K_n avoiding red K_red and blue K_blue."""
    edges = {edge: i for i, edge in enumerate(combinations(range(n), 2), 1)}
    cnf = CNF(len(edges))
    for size, sign in [(red, -1), (blue, 1)]:
        for clique in combinations(range(n), size):
            cnf.add(*(sign * edges[edge] for edge in combinations(clique, 2)))
    return cnf


def schur(n: int, colors: int) -> CNF:
    """Color [1,n] without a monochromatic x + y = z. Allow x = y."""
    cnf = CNF(n * colors)

    def var(i, c):
        return (i - 1) * colors + c + 1

    for i in range(1, n + 1):
        cnf.exactly_one(var(i, c) for c in range(colors))
    for x in range(1, n // 2 + 1):
        for y in range(x, n - x + 1):
            for c in range(colors):
                terms = (x, x + y) if x == y else (x, y, x + y)
                cnf.add(*(-var(i, c) for i in terms))
    return cnf


def progression(n: int, k: int) -> CNF:
    """Two-color [1,n] without a monochromatic k-term arithmetic progression."""
    cnf = CNF(n)
    for step in range(1, (n - 1) // (k - 1) + 1):
        for start in range(1, n - (k - 1) * step + 1):
            xs = [start + step * i for i in range(k)]
            cnf.add(*xs)
            cnf.add(*(-x for x in xs))
    return cnf


def random_three(n: int, seed: int) -> CNF:
    """A reproducible 3-CNF near the usual random satisfiability threshold."""
    from random import Random

    rng = Random(seed)
    cnf = CNF(n)
    for _ in range((426 * n + 50) // 100):
        cnf.add(*(v if rng.getrandbits(1) else -v for v in rng.sample(range(1, n + 1), 3)))
    return cnf


def renumber(cnf: CNF, seed: int) -> CNF:
    """Rename variables bijectively, preserving clause and literal order."""
    from random import Random

    mapping = list(range(1, cnf.variables + 1))
    Random(seed).shuffle(mapping)
    result = CNF(cnf.variables)
    for clause in cnf.clauses:
        result.add(*(mapping[x - 1] if x > 0 else -mapping[-x - 1] for x in clause))
    return result
