"""Render the audited measurements as dependency-free SVG figures."""

import argparse
import math
from html import escape
from pathlib import Path

from records import DECIDED, load_run, read_csv, validate_audit
from report import group

INK = "#182B43"
SUB = "#526479"
LINE = "#DCE4ED"
ACCENT = "#087F75"
NAMES = {
    "vsids": "K · VSIDS", "adaptive": "K · Adaptive", "auto": "K · Auto",
    "cadical": "CaDiCaL", "minisat": "MiniSAT", "kissat": "Kissat",
    "dpll": "DPLL", "input": "Input", "ranked": "Ranked", "alternate": "Alternate",
    "fixed": "Fixed", "negative": "Negative phase", "glue": "Glue restarts",
    "no-minimize": "No minimization", "no-restart": "No restarts", "no-reduce": "No reduction",
    "vector": "Nested vectors",
}
COLORS = {
    "auto": ACCENT, "adaptive": "#0875C6", "vsids": "#5E4BAD",
    "input": "#BD5326", "ranked": "#6B7891", "fixed": "#80612A", "dpll": "#293C58",
    "negative": "#2A6572", "glue": "#758514", "alternate": "#9E3F7A",
    "no-minimize": "#784B35", "no-restart": "#BC3141", "no-reduce": "#557C4D",
    "cadical": "#BC4C16", "minisat": "#905021", "kissat": "#AE2468", "vector": "#9D5116",
}
FAMILIES = {
    "php": "Pigeonhole", "mycielski": "Mycielski", "queens": "Queens",
    "ramsey": "Ramsey", "additive": "Schur + van der Waerden", "flat": "SATLIB Flat",
    "hole": "DIMACS Hole", "uf": "SATLIB UF", "uuf": "SATLIB UUF", "random": "Random 3-SAT",
}


class Figure:
    width = 1000

    def __init__(self, title, subtitle, height):
        self.height = height
        self.lines = [
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {height}" '
            f'width="{self.width}" height="{height}" role="img" aria-labelledby="title desc">',
            f'<title id="title">{escape(title)}</title><desc id="desc">{escape(subtitle)}</desc>',
            '<rect width="100%" height="100%" fill="#FFFFFF" rx="12"/>',
            '<g font-family="DejaVu Sans, sans-serif" fill="#182B43">',
        ]
        self.text(32, 42, title, 25, weight=700)
        self.text(32, 71, subtitle, 15, color=SUB)

    def text(self, x, y, label, size=14, color=INK, anchor="start", weight=400):
        self.lines.append(f'<text x="{x:g}" y="{y:g}" font-size="{size}" fill="{color}" '
                          f'text-anchor="{anchor}" font-weight="{weight}">{escape(str(label))}</text>')

    def rect(self, x, y, width, height, color, radius=0):
        self.lines.append(f'<rect x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}" '
                          f'fill="{color}" rx="{radius:g}"/>')

    def line(self, x1, y1, x2, y2, color=LINE, width=1):
        self.lines.append(f'<path d="M{x1:g},{y1:g} L{x2:g},{y2:g}" fill="none" '
                          f'stroke="{color}" stroke-width="{width:g}"/>')

    def write(self, path):
        path.write_text("\n".join(self.lines + ["</g>", "</svg>", ""]), encoding="utf-8")


def scores(directory, meta, title):
    rows = [r for r in read_csv(directory / "summary.csv") if r["scope"] == "all"]
    limit = meta["wall_ms"] / 1000
    n = rows[0]["instances"]
    subtitle = f"{n} inputs   /   {meta['repeats']} rounds   /   {limit:g} s per run   /   Lower PAR-2 is better"
    fig = Figure(title, subtitle, 167 + 39 * len(rows))
    for x, label, anchor in [(32, "Solver or policy", "start"), (225, "Mean PAR-2 (s)", "start"),
                             (818, "Solved trials", "end"), (966, "Max RSS (MiB)", "end")]:
        fig.text(x, 108, label, 14, SUB, anchor, 700)
    fig.line(32, 120, 968, 120)
    worst = max(float(r["par2_mean_s"]) for r in rows)
    for i, row in enumerate(rows):
        y = 146 + 39 * i
        key = row["solver"]
        score = float(row["par2_mean_s"])
        color = COLORS[key] if key in ("vsids", "auto", "adaptive", "cadical", "kissat", "minisat") else "#7892AD"
        width = 385 * score / worst
        fig.text(32, y, NAMES[key], 15, weight=600)
        fig.rect(225, y - 14, width, 17, color, 3)
        fig.text(236 + width, y, f"{score:.4f}", 14, weight=600)
        fig.text(818, y, f"{row['solved']} / {row['trials']}", 15, anchor="end")
        fig.text(966, y, f"{float(row['max_peak_mib']):.1f}", 15, anchor="end")
    fig.text(32, fig.height - 16, "PAR-2 charges twice the limit for an unsolved trial. Peak memory includes timeouts.", 13, SUB)
    fig.write(directory / "scores.svg")


def families(directory, meta):
    rows = read_csv(directory / "families.csv")
    solvers = list(meta["solvers"])
    groups = group(rows, "family")
    fig = Figure("Runtime by problem family", "Cells show mean PAR-2 in seconds. A darker cell indicates a larger penalty.",
                 167 + 46 * len(groups))
    width = 744 / len(solvers)
    for i, solver in enumerate(solvers):
        fig.text(224 + (i + 0.5) * width, 109, NAMES[solver], 14, anchor="middle", weight=600)
    for j, family in enumerate(sorted(groups, key=lambda f: FAMILIES[f])):
        y = 123 + 46 * j
        fig.text(32, y + 24, FAMILIES[family], 14, weight=600)
        values = {r["solver"]: float(r["par2_mean_s"]) for r in groups[family]}
        for i, solver in enumerate(solvers):
            score = values[solver]
            t = math.log1p(10 * score) / math.log1p(meta["wall_ms"] / 50)
            col = "#" + "".join(f"{round(a + t * (b-a)):02x}" for a, b in zip((242, 247, 253), (23, 60, 102)))
            fig.rect(224 + i * width, y, width - 5, 40, col, 4)
            fig.text(221.5 + (i + 0.5) * width, y + 25, f"{score:.3f}", 15,
                     "#FFFFFF" if t > 0.6 else INK, "middle", 600)
    fig.text(32, fig.height - 15, "Colors use a logarithmic scale from zero to twice the timeout. Families differ in size.", 13, SUB)
    fig.write(directory / "families.svg")


def solved_by_time(directory, meta, rows):
    by_solver = group(rows, "solver")
    ceiling = meta["wall_ms"] / 1000
    count = len(group(rows, "instance"))
    fig = Figure("How many inputs finish within the budget?",
                 "Each curve counts validated answers returned by time t, averaged over rounds.", 530)
    left, right, top, bottom = 95, 949, 140, 452

    def x(t):
        return left + (right - left) * math.log(max(0.001, t) / 0.001) / math.log(ceiling / 0.001)

    def y(n):
        return bottom - (bottom - top) * n / count

    for i in range(6):
        level = count * i / 5
        fig.text(left - 15, y(level) + 5, f"{level:g}", 13, SUB, "end")
        fig.line(left, y(level), right, y(level))
    for tick in (0.001, 0.003, 0.01, 0.03, 0.1, 0.3, 1, 2, 5):
        if tick > ceiling:
            continue
        fig.line(x(tick), top, x(tick), bottom)
        fig.text(x(tick), bottom + 24, f"{tick:g}", 13, SUB, "middle")
    for i, key in enumerate(meta["solvers"]):
        color = COLORS[key]
        fig.line(33 + i * 158, 104, 55 + i * 158, 104, color, 4)
        fig.text(63 + i * 158, 109, NAMES[key], 14, weight=600)
        coords = [f"M{left},{bottom}"]
        data = sorted(float(r["wall_s"]) for r in by_solver[key] if r["status"] in DECIDED)
        for n, time in enumerate(data, 1):
            coords.append(f"H{x(time):.2f}V{y(n / meta['repeats']):.2f}")
        coords.append(f"H{right}")
        fig.lines.append(f'<path d="{"".join(coords)}" fill="none" stroke="{color}" stroke-width="2.2"/>')
    fig.text((left + right) / 2, 508, "Wall time in seconds (log scale, values below 1 ms grouped at the left)", 14, SUB, "middle")
    fig.write(directory / "curves.svg")


def storage(directory):
    groups = group(read_csv(directory / "instances.csv"), "instance")
    fig = Figure("Input storage and peak memory",
                 "Median child peak RSS in MiB across five runs. Each pair uses identical VSIDS search.", 468)
    max_rss = max(float(r["median_peak_mib"]) for rows in groups.values() for r in rows)
    for i, (name, data) in enumerate(sorted(groups.items(), key=lambda g: int(g[0].split("-")[-1]))):
        y = 120 + i * 53
        fig.text(32, y + 3, name.replace("queens-", "N = "), 15, weight=600)
        for row in data:
            packed = row["solver"] == "vsids"
            offset = 0 if packed else -19
            rss = float(row["median_peak_mib"])
            width = 737 * rss / max_rss
            fig.rect(145, y + offset, width, 15, ACCENT if packed else "#6F7D99", 3)
            fig.text(155 + width, y + 13 + offset, f"{rss:.2f}", 13, weight=600)
    for i, (label, color) in enumerate([("Nested vectors", "#6F7D99"), ("Packed integers", ACCENT)]):
        fig.rect(144 + 236 * i, 420, 21, 12, color, 2)
        fig.text(175 + 236 * i, 432, label, 14, weight=600)
    fig.write(directory / "storage.svg")


def main(directory):
    meta, _, rows = load_run(directory)
    validate_audit(directory, rows)
    if meta["suite"] == "storage":
        storage(directory)
        return
    title = "Solver comparison" if meta["suite"] == "final" else "Development comparison"
    scores(directory, meta, title)
    if meta["suite"] == "final":
        solved_by_time(directory, meta, rows)
        families(directory, meta)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    main(parser.parse_args().directory)
