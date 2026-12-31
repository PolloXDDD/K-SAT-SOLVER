"""Benchmark commands. All comparisons run uncompressed local files."""

from pathlib import Path

KSAT = "build/ksat"
VECTOR = "build/vector/ksat"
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
    "auto": [KSAT, "--branch=auto"],
    "vector": [VECTOR, "--branch=vsids"],
    "cadical": [str(DEPS / "cadical"), "-q"],
    "minisat": [str(DEPS / "minisat"), "-verb=0"],
    "kissat": [str(DEPS / "kissat"), "-q"],
}
COUNTERS = ("decisions", "implications", "conflicts", "propagations", "learned",
            "minimized", "restarts", "reductions", "deleted", "input_decisions",
            "switches", "glue_sum")
PROFILES = {
    "development": ["vsids", "fixed", "ranked", "input", "alternate", "adaptive", "glue",
                    "no-restart", "negative", "no-minimize", "no-reduce", "dpll"],
    "followup": ["vsids", "ranked", "adaptive", "auto"],
    "storage": ["vsids", "vector"],
    "comparison": ["vsids", "adaptive", "cadical", "minisat", "kissat"],
    "evaluation": ["vsids", "adaptive", "auto", "cadical", "minisat", "kissat"],
    "all": [s for s in CONFIG if s != "vector"],
}


def project(name):
    return CONFIG[name][0] in (KSAT, VECTOR)


def command(name, cnf, result, proof=None, stats=False):
    args = list(CONFIG[name])
    if project(name):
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
