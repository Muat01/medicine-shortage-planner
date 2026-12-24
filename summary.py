"""Turns results/runs.json into the numbers and the table used in the paper."""
import csv, json, pathlib
import numpy as np

HERE = pathlib.Path(__file__).parent


def load():
    R = json.loads((HERE / "results/runs.json").read_text())
    return R, {(r["case"], r["plan"], r["budget"]): r for r in R if r["seed"] == 0}


class Boot:
    """Resamples the 200 test histories; plans are compared on the same histories."""
    def __init__(self, n=200, seed=5):
        self.i = np.random.default_rng(seed).integers(0, n, (4000, n))

    def mean(self, a):
        s = np.array(a["path"])[self.i].mean(1)
        return [a["unmet"], *np.percentile(s, [2.5, 97.5])]

    def change(self, a, b):
        x, y = np.array(a["path"]), np.array(b["path"])
        s = 100 * (x[self.i].mean(1) / y[self.i].mean(1) - 1)
        return [100 * (x.mean() / y.mean() - 1), *np.percentile(s, [2.5, 97.5])]


def numbers():
    R, K = load()
    B = Boot()
    r = lambda v: [round(float(x), 4) for x in v]
    out = dict(none=r(B.mean(K["base", "none", 0.0])), budgets={}, cases={}, runs=len(R))
    for b in (.02, .05, .10, .15, .18):
        u, j = K["base", "uniform", b], K["base", "joint", b]
        out["budgets"][f"{b:.2f}"] = dict(uniform=r(B.mean(u)), joint=r(B.mean(j)), one_by_one=r(B.mean(K["base", "one by one", b])), stock=r(B.mean(K["base", "stock", b])),
                                          ignoring_sharing=r(B.mean(K["base", "joint, sharing ignored", b])), change=r(B.change(j, u)), worst=[round(u["worst5"], 3), round(j["worst5"], 3)],
                                          lines=[round(x, 2) for x in j["lines"]], on_line=j["qualified"], bound=round(j["bound"], 3), spend=j["cost"])
    out["joint10_vs_six_months"] = r(B.change(K["base", "joint", .10], K["base", "uniform", .18]))
    for (c, p, b), j in K.items():
        if p == "joint" and c != "base":
            u = K.get((c, "uniform", b))
            out["cases"][f"{c} @ {b:.2f}"] = dict(uniform=round(u["unmet"], 3), joint=round(j["unmet"], 3), change=r(B.change(j, u)), upgraded=j["upgraded"])
    w = K["base", "joint, worst years", .05]
    out["worst_years_plan"] = dict(unmet=round(w["unmet"], 3), worst=round(w["worst5"], 3))
    a, i = K["all stops shared", "joint", .05], K["all stops shared", "joint, sharing ignored", .05]
    out["all_shared"] = dict(joint=round(a["unmet"], 3), ignoring=round(i["unmet"], 3))
    return out, R


if __name__ == "__main__":
    o, R = numbers()
    (HERE / "results/model_numbers.json").write_text(json.dumps(o, indent=1))
    with open(HERE / "results/model_results.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["case", "plan", "budget_share_of_spend", "plant_split_seed", "unmet_percent", "worst_5pct_years_percent", "drugs_short_at_once", "backup_capacity", "drugs_on_backup", "plants_upgraded"])
        for r in sorted(R, key=lambda r: (r["case"] != "base", r["case"], r["budget"], r["plan"], r["seed"])):
            w.writerow([r["case"], r["plan"], r["budget"], r["seed"], round(r["unmet"], 3), round(r["worst5"], 3), round(r["drugs_short"], 3), round(r["capacity"], 2), r["qualified"], r["upgraded"]])
    print(json.dumps({k: v for k, v in o.items() if k != "cases"}, indent=0)[:3500])
    for k, v in o["cases"].items():
        print(k, v)
