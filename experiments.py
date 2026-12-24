"""Runs every comparison of the study and writes results/runs.json."""
import json, pathlib, sys, time
from dataclasses import replace
from multiprocessing import Pool
import numpy as np
import shortage_model as sm

HERE = pathlib.Path(__file__).parent
OUT = HERE / "results" / "runs.json"
BASE = sm.Params()
BUDGETS = (.02, .05, .10, .15, .18)
SENS = {
    "no shared stops": dict(shared=0.0), "all stops shared": dict(shared=1.0),
    "4 drugs per plant": dict(plant_size=4), "20 drugs per plant": dict(plant_size=20),
    "equal market shares": dict(equal_shares=True),
    "no surge": dict(surge=0.0), "surge 40 %": dict(surge=.4),
    "backup in 1 month": dict(lead=1), "backup in 6 months": dict(lead=6), "backup in 12 months": dict(lead=12),
    "backup line x0.5": dict(cap_cost=BASE.cap_cost * .5), "backup line x2": dict(cap_cost=BASE.cap_cost * 2),
    "backup line x4": dict(cap_cost=BASE.cap_cost * 4), "qualification x3": dict(qual_cost=BASE.qual_cost * 3),
    "holding cost 20 %": dict(hold=.20),
    "upgrade cost 0.5 %": dict(upgrade_cost=.005), "upgrade cost 1 %": dict(upgrade_cost=.01), "upgrade cost 2 %": dict(upgrade_cost=.02),
    "ordinary drugs need 3 lines": dict(general_lines=3),
    "backup never fails": dict(backup_fails=False), "smallest line 2 drugs": dict(min_line=2.0),
    "repairs 6.4 months": dict(plant_mttr=195 / 365, api_mttr=195 / 365),
}


def job(a):
    name, plan, budget, change, seed = a
    t = time.time()
    p = replace(BASE, **change)
    rows, drugs = sm.load(HERE / "data/drug_maker.csv", HERE / "data/current_shortage_records.csv")
    net = sm.build_network(rows, drugs, p, seed)
    B = budget * 12 * len(drugs)
    if plan == "none":
        pl = sm.empty_plan(net)
    elif plan == "uniform":
        pl = sm.uniform_plan(net, p, B)
    else:
        kw = {"stock": dict(use=("stock",)), "one by one": dict(silo=True), "joint": {}, "joint, worst years": dict(tail=.5),
              "joint, sharing ignored": dict(train=replace(p, shared=0.0))}[plan]
        pl = sm.plan_for(net, p, B, **kw)
    un = sm.simulate(pl, net, p, sm.scenarios(net, p, 200, 20, 999))
    m = {k: float(v) for k, v in sm.metrics(un).items()}
    return dict(case=name, plan=plan, budget=budget, seed=seed, **m, cost={k: float(v) for k, v in sm.cost(pl, net, p).items()},
                capacity=float(np.sum(pl.capacity if pl.own_capacity is None else pl.own_capacity)), lines=[float(v) for v in pl.capacity], qualified=int(pl.qualified.sum()),
                upgraded=int(pl.upgraded.sum()), stock=[float(v) for v in pl.stock], q=[int(v) for v in pl.qualified],
                bound=getattr(pl, "bound", None), path=(100 * un.mean((1, 2))).round(5).tolist(), per_drug=(100 * un.mean((0, 2))).round(4).tolist(),
                seconds=round(time.time() - t))


def jobs():
    J = [("base", "none", 0.0, {}, 0)]
    for b in BUDGETS:
        J += [("base", k, b, {}, 0) for k in ("joint", "joint, sharing ignored", "one by one", "stock", "uniform")]
    J.append(("base", "joint, worst years", .05, {}, 0))
    for n, c in SENS.items():
        J += [(n, "none", 0.0, c, 0), (n, "uniform", .05, c, 0), (n, "one by one", .05, c, 0), (n, "joint", .05, c, 0)]
    J += [("all stops shared", "joint, sharing ignored", .05, SENS["all stops shared"], 0),
          ("20 drugs per plant, all shared", "joint", .05, dict(shared=1.0, plant_size=20), 0),
          ("20 drugs per plant, all shared", "joint, sharing ignored", .05, dict(shared=1.0, plant_size=20), 0),
          ("20 drugs per plant, all shared", "uniform", .05, dict(shared=1.0, plant_size=20), 0)]
    for n in ("backup line x2", "backup line x4", "qualification x3", "backup in 6 months", "backup in 12 months", "ordinary drugs need 3 lines",
              "no surge", "equal market shares", "repairs 6.4 months"):
        J += [(n, "uniform", .10, SENS[n], 0), (n, "joint", .10, SENS[n], 0), (n, "uniform", .18, SENS[n], 0)]
    for s in (1, 2):
        J += [(f"plant split {s}", k, .05, {}, s) for k in ("uniform", "joint")]
    return J


if __name__ == "__main__":
    OUT.parent.mkdir(exist_ok=True)
    done = json.loads(OUT.read_text()) if OUT.exists() else []
    have = {(r["case"], r["plan"], r["budget"], r["seed"]) for r in done}
    todo = [j for j in jobs() if (j[0], j[1], j[2], j[4]) not in have]
    with Pool(2) as pool:
        for r in pool.imap_unordered(job, todo):
            done.append(r)
            OUT.write_text(json.dumps(done))
            print(r["case"], "|", r["plan"], r["budget"], round(r["unmet"], 3), round(r["worst5"], 2), "cap", round(r["capacity"], 2), "q", r["qualified"], "up", r["upgraded"], r["seconds"], "s", flush=True)
