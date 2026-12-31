"""Benchmark commands. All comparisons run uncompressed local files."""

from pathlib import Path

KSAT = "build/ksat"
DEPS = Path(".deps/bin")
MEASURE = "build/measure"
CONFIG = {
    "vsids": [KSAT, "--branch=vsids"],
    "fixed": [KSAT, "--branch=fixed"],
    "ranked": [KSAT, "--branch=ranked"],
    "input": [KSAT, "--branch=input"],
    "alternate": [KSAT, "--branch=alternate"],
    "adaptive": [KSAT, "--branch=adaptive"],
    "glue": [KSAT, "--branch=vsids", "--restart=glue"],
    "no-restart": [KSAT, "--branch=vsids", "--restart=none"],
    "negative": [KSAT, "--branch=vsids", "--phase=negative"],
    "no-minimize": [KSAT, "--branch=vsids", "--no-minimize"],
    "no-reduce": [KSAT, "--branch=vsids", "--reduce=0"],
    "dpll": [KSAT, "--engine=dpll"],
    "cadical": [str(DEPS / "cadical"), "-q"],
    "minisat": [str(DEPS / "minisat"), "-verb=0"],
    "kissat": [str(DEPS / "kissat"), "-q"],
}
COUNTERS = ("decisions", "implications", "conflicts", "propagations", "learned",
            "minimized", "restarts", "reductions", "deleted", "input_decisions",
            "switches", "glue_sum")
PROFILES = {
    "development": list(CONFIG)[:-3],
    "comparison": ["vsids", "adaptive", "cadical", "minisat", "kissat"],
    "all": list(CONFIG),
}


def command(name, cnf, result, proof=None, stats=False):
    args = list(CONFIG[name])
    if args[0] == KSAT:
        if stats:
            args.append("--stats")
        if proof:
            args.append(f"--proof={proof}")
        args.append(str(cnf))
    else:
        args.append(str(cnf))
        if name == "minisat":
            args.append(str(result))
        elif proof:
            args.append(str(proof))
    return args
