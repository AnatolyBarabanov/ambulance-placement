"""
Collects the project's results into one file the website can load:
    frontend/data/results.js

Run from the repo root (after scripts/make_real_county.py):
    python scripts/make_results_data.py
    python scripts/make_results_data.py --ignore=tests/test_real_county.py   (extra arguments go to pytest)

What it collects
    runtime   Bello's speed measurements (experiments/results/runtime_results.csv)
    tests     the result of every automated test (runs pytest)
    real      on the real Montgomery County: today's 40 stations vs. our algorithms with 40 stations,
              broken down by urban / suburban / rural, plus the efficiency-equity trade-off curve
"""

import csv
import datetime
import json
import os
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET

sys.path.insert(0, os.getcwd())
from backend.graph.pcenter import greedy_pcenter  # noqa: E402  (Bello)
from backend.placement import greedy_max_coverage, greedy_set_cover, tradeoff_curve  # noqa: E402
from backend.placement.tradeoff import tail_mean  # noqa: E402

OUT = "frontend/data/results.js"
RUNTIME_CSV = "experiments/results/runtime_results.csv"
REAL_DATA = "frontend/data/montgomery.js"
T, P = 8, 40  # 8-minute goal, same number of stations as today
CURVE_P = 15  # trade-off curve: "what if the county could only afford 15 stations?" (with 40, nearly everyone is reached either way)
OWNERS = {"test_placement": "Anatoly", "test_graph": "Bello", "test_real_county": "Bello", "test_simulation": "Alex"}


# ---------------------------------------------------------------- 1. speed measurements
def read_runtime():
    rows = []
    for r in csv.DictReader(open(RUNTIME_CSV, encoding="utf-8")):
        rows.append({
            "algorithm": r["algorithm"],
            "n": int(r["neighborhoods"]),
            "mean_ms": round(float(r["mean_ms"]), 4),
            "theory": float(r["theoretical_growth"]),
        })
    return rows


# ---------------------------------------------------------------- 2. automated tests
def run_tests(extra_args):
    with tempfile.TemporaryDirectory() as tmp:
        xml_path = os.path.join(tmp, "results.xml")
        subprocess.run([sys.executable, "-m", "pytest", "-q", f"--junitxml={xml_path}", *extra_args], check=False)
        root = ET.parse(xml_path).getroot()
    files = {}
    for case in root.iter("testcase"):
        module = case.get("classname", "").split(".")
        file = next((m for m in module if m.startswith("test_")), module[0])
        group = module[-1] if module[-1] != file else ""
        status = "failed" if case.find("failure") is not None or case.find("error") is not None else (
            "skipped" if case.find("skipped") is not None else "passed")
        f = files.setdefault(file, {"owner": OWNERS.get(file, "Team"), "cases": [], "source": "this run"})
        f["cases"].append({"group": group, "name": case.get("name"), "status": status})
    add_saved_logs(files)
    return files


def add_saved_logs(files):
    """Test files that couldn't run here (e.g. map packages not installed) are filled in from
    Bello's saved pytest log, and marked as such on the website."""
    log = "experiments/results/final_test_results.txt"  # Bello's pytest log (graph + real county)
    if "test_real_county" in files or not os.path.exists(log):
        return
    raw = open(log, "rb").read()
    text = raw.decode("utf-16") if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-8")
    cases = []
    for line in text.splitlines():
        if line.startswith("tests/test_real_county.py::") and (" PASSED" in line or " FAILED" in line):
            parts = line.split()[0].split("::")
            cases.append({"group": parts[1] if len(parts) > 2 else "", "name": parts[-1],
                          "status": "passed" if " PASSED" in line else "failed"})
    if cases:
        files["test_real_county"] = {"owner": "Bello", "cases": cases, "source": "Bello's saved test log"}


# ---------------------------------------------------------------- 3. real county comparison
def load_real():
    text = open(REAL_DATA, encoding="utf-8").read()
    start = text.index("APO.REAL_COUNTY = ") + len("APO.REAL_COUNTY = ")
    return json.loads(text[start:text.rstrip().rindex(";")])


def evaluate(stations, ids, nodes, rows):
    """Coverage within T, population-weighted average, worst, worst-10% average, and the same by area type."""
    resp = {v: min(rows[s][v] if rows[s][v] is not None else float("inf") for s in stations) for v in ids}

    def summary(group):
        pop = sum(nodes[v]["population"] for v in group)
        return {
            "people": pop,
            "covered_pct": round(100 * sum(nodes[v]["population"] for v in group if resp[v] <= T) / pop, 1),
            "avg": round(sum(resp[v] * nodes[v]["population"] for v in group) / pop, 2),
            "worst": round(max(resp[v] for v in group), 2),
        }

    result = summary(ids)
    result["worst10_avg"] = round(tail_mean([resp[v] for v in ids]), 2)
    result["by_area"] = {a: summary([v for v in ids if nodes[v]["area"] == a]) for a in ("urban", "suburban", "rural")}
    return result


def real_county():
    data = load_real()
    nodes = data["nodes"]
    ids = [v["id"] for v in nodes if not v.get("siteOnly")]
    rows = {int(k): v for k, v in data["rows"]["normal"].items()}
    sites = sorted(rows)
    population = [v["population"] for v in nodes]

    def dist_of(s):
        return [x if x is not None else float("inf") for x in rows[s]]

    cache = {s: dist_of(s) for s in sites}
    dist = cache.__getitem__

    plans = [{"name": "Today's real EMS stations", "tech": "Montgomery County data", "owner": "", "stations": data["today"]}]
    t0 = time.perf_counter()
    plans.append({"name": "Reach the most people", "tech": "greedy maximal coverage", "owner": "Anatoly",
                  "stations": greedy_max_coverage(ids, sites, dist, T, P, population)})
    plans[-1]["ms"] = round(1000 * (time.perf_counter() - t0), 1)
    t0 = time.perf_counter()
    matrix = {s: {v: cache[s][v] for v in ids} for s in sites}
    plans.append({"name": "Help the worst-served area", "tech": "greedy p-center", "owner": "Bello",
                  "stations": greedy_pcenter(matrix, P)["selected_stations"]})
    plans[-1]["ms"] = round(1000 * (time.perf_counter() - t0), 1)
    t0 = time.perf_counter()
    plans.append({"name": "Fewest stations to reach everyone", "tech": "greedy set cover", "owner": "Anatoly",
                  "stations": greedy_set_cover(ids, sites, dist, T)[0]})
    plans[-1]["ms"] = round(1000 * (time.perf_counter() - t0), 1)
    for plan in plans:
        plan["metrics"] = evaluate(plan["stations"], ids, nodes, rows)
        plan["count"] = len(plan["stations"])
        del plan["stations"]

    print("Computing the trade-off curve on the real county (this takes a minute or two)...")
    t0 = time.perf_counter()
    curve = tradeoff_curve(ids, sites, dist, T, CURVE_P, population)
    print(f"  done in {time.perf_counter() - t0:.0f}s")
    curve = [{k: (round(v, 2) if isinstance(v, float) else v) for k, v in pt.items() if k != "stations"} for pt in curve]
    return {"T": T, "p": P, "curve_p": CURVE_P, "plans": plans, "curve": curve}


# ---------------------------------------------------------------- write
if __name__ == "__main__":
    results = {
        "generated": datetime.date.today().isoformat(),
        "runtime": read_runtime(),
        "tests": run_tests(sys.argv[1:]),
        "real": real_county(),
    }
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("/* Project results for the website. GENERATED by scripts/make_results_data.py */\n")
        f.write("window.APO = window.APO || {};\nAPO.RESULTS = ")
        json.dump(results, f, indent=1)
        f.write(";\n")
    total = sum(len(f["cases"]) for f in results["tests"].values())
    passed = sum(c["status"] == "passed" for f in results["tests"].values() for c in f["cases"])
    print(f"Wrote {OUT}: {len(results['runtime'])} speed measurements, {passed}/{total} tests passed, "
          f"{len(results['real']['curve'])} trade-off points")
