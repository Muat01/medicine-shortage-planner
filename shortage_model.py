"""Protecting a set of injectable drugs that are made in shared plants.

Money is in units of one month's supply of one drug (every drug has the same
price and the same demand: an assumption). Time is in months.
"""
from __future__ import annotations
from dataclasses import dataclass, replace
import collections, csv, re
import numpy as np
from scipy import sparse
from scipy.optimize import milp, LinearConstraint, Bounds


@dataclass(frozen=True)
class Params:
    # failure and repair, Tucker & Daskin 2022 (years)
    plant_mtbf: float = 28.2
    plant_mttr: float = 0.8
    api_mtbf: float = 17.3
    api_mttr: float = 1.2
    line_mtbf: float = 8.5
    line_mttr: float = 0.08
    shared: float = 0.53        # share of plant stops that hit every drug in the plant
    upgrade_cut: float = 0.5    # share of plant and line stops an upgrade avoids
    surge: float = 0.2          # extra output surviving makers can give (assumed)
    lead: int = 3               # months before the backup line delivers (assumed)
    refill: float = 0.25        # months of stock rebuilt per normal month (assumed)
    min_line: float = 1.0       # smallest backup line, in drugs' full demand (assumed)
    backup_fails: bool = True   # backup line and its ingredient supply fail like any other
    general_lines: int = 1      # split ordinary drugs over this many lines
    plant_size: int = 8         # drugs of the set per plant (assumed)
    equal_shares: bool = False  # else market share falls as 1/rank (assumed)
    # yearly costs
    hold: float = 0.36          # of value per year (Jia & Zhao via Tucker 2019)
    cap_cost: float = 12 * 97.5 / 500    # plant + line fixed cost over sales, Tucker 2019
    qual_cost: float = 12 * 33 / 500     # supplier fixed cost over sales, Tucker 2019
    upgrade_cost: float = 0.05  # of the plant's sales (assumed)


@dataclass
class Network:
    drugs: list
    arc_drug: np.ndarray
    arc_plant: np.ndarray
    share: np.ndarray
    n_plants: int
    group: np.ndarray = None     # backup line each drug needs

    def __post_init__(self):
        if self.group is None:
            self.group = np.zeros(len(self.drugs), int)

    @property
    def n_lines(self):
        return int(self.group.max()) + 1

    @property
    def volume(self):
        """Yearly sales of each plant within the set."""
        return 12 * np.bincount(self.arc_plant, self.share, self.n_plants)


# Drugs that cannot share a filling line with the others.
CYTOTOXIC = {"azacitidine", "carboplatin", "ifosfamide", "methotrexate", "vinblastine"}
PENICILLIN = {"penicillin g"}


def line_group(drug):
    return 1 if drug in CYTOTOXIC else 2 if drug in PENICILLIN else 0


def build_network(rows, drugs, p: Params, seed=0) -> Network:
    """Real drug-maker pairs; the split of a maker's drugs over plants is assumed."""
    rng = np.random.default_rng(seed)
    port = collections.Counter()
    pairs = collections.defaultdict(set)
    for r in rows:
        mk = r["maker"] or "?" + re.sub(r"[^a-z]", "", r["seller"].lower())[:8]
        pairs[r["drug"]].add(mk)
    for d in pairs:
        for m in pairs[d]:
            port[m] += 1
    bym = collections.defaultdict(list)
    for i, d in enumerate(drugs):
        for m in pairs[d]:
            bym[m].append(i)
    plant, k = {}, 0
    for m in sorted(bym):
        ds = rng.permutation(bym[m])
        for c in range(0, len(ds), p.plant_size):
            for i in ds[c:c + p.plant_size]:
                plant[(int(i), m)] = k
            k += 1
    a_d, a_p, sh = [], [], []
    for i, d in enumerate(drugs):
        ms = sorted(pairs[d], key=lambda m: (-port[m], m))
        w = np.ones(len(ms)) if p.equal_shares else 1 / np.arange(1, len(ms) + 1)
        for m, s in zip(ms, w / w.sum()):
            a_d.append(i); a_p.append(plant[(i, m)]); sh.append(s)
    return Network(list(drugs), np.array(a_d), np.array(a_p), np.array(sh), k,
                   np.array([line_group(d) or (2 + i % p.general_lines if i % p.general_lines else 0)
                             for i, d in enumerate(drugs)]))


def _up_down(rng, shape, T, mtbf, mttr, cut):
    """0/1 down state per month; second array keeps only stops an upgrade cannot avoid."""
    n = int(np.prod(shape))
    down, hard = np.zeros((n, T), bool), np.zeros((n, T), bool)
    pf, pr = 1 / (12 * mtbf), min(1.0, 1 / (12 * mttr))
    state = rng.random(n) < pf / (pf + pr)
    avoid = rng.random(n) < cut
    for t in range(T):
        down[:, t] = state
        hard[:, t] = state & ~avoid
        u = rng.random(n)
        new = ~state & (u < pf)
        state = np.where(state, u >= pr, new)
        avoid = np.where(new, rng.random(n) < cut, avoid)
    return down.reshape(*shape, T), hard.reshape(*shape, T)


def scenarios(net: Network, p: Params, paths, years, seed):
    """down and hard (upgrade cannot avoid), paths x arcs x months; ok: backup can make the drug, paths x drugs x months."""
    rng = np.random.default_rng(seed)
    T, A = 12 * years, len(net.share)
    down = np.zeros((paths, A, T), bool)
    hard = np.zeros((paths, A, T), bool)

    def add(d, h):
        nonlocal down, hard
        down |= d
        hard |= h
    if p.shared > 0:
        d, h = _up_down(rng, (paths, net.n_plants), T, p.plant_mtbf / p.shared, p.plant_mttr, p.upgrade_cut)
        add(d[:, net.arc_plant], h[:, net.arc_plant])
    if p.shared < 1:
        add(*_up_down(rng, (paths, A), T, p.plant_mtbf / (1 - p.shared), p.plant_mttr, p.upgrade_cut))
    add(*_up_down(rng, (paths, A), T, p.line_mtbf, p.line_mttr, p.upgrade_cut))
    add(*_up_down(rng, (paths, A), T, p.api_mtbf, p.api_mttr, 0.0))
    n = len(net.drugs)
    ok = np.ones((paths, n, T), bool)
    if p.backup_fails:
        line = _up_down(rng, (paths, net.n_lines), T, p.plant_mtbf, p.plant_mttr, 0)[0]
        ok = ~line[:, net.group] & ~_up_down(rng, (paths, n), T, p.api_mtbf, p.api_mttr, 0)[0]
    return down, hard, ok


def deficits(net, p, down):
    """Share of demand missing after surviving makers surge: paths x drugs x months."""
    P, A, T = down.shape
    lost = np.zeros((P, len(net.drugs), T))
    for a in range(A):
        lost[:, net.arc_drug[a]] += net.share[a] * down[:, a]
    return np.maximum(0, (1 + p.surge) * lost - p.surge)


@dataclass
class Plan:
    stock: np.ndarray
    qualified: np.ndarray
    capacity: np.ndarray                     # one per backup line
    upgraded: np.ndarray
    own_capacity: np.ndarray | None = None   # used when lines are not shared
    status: str = ""
    gap: float = 0.0


def cost(plan: Plan, net, p):
    cap = np.sum(plan.capacity) if plan.own_capacity is None else plan.own_capacity.sum()
    return dict(stock=p.hold * plan.stock.sum(), backup=p.cap_cost * cap + p.qual_cost * plan.qualified.sum(),
                quality=p.upgrade_cost * float(net.volume @ plan.upgraded))


def simulate(plan: Plan, net, p, scen):
    """Month by month with no view of the future. Returns unmet, paths x drugs x months."""
    down, hard, ok = scen
    eff = np.where(plan.upgraded[net.arc_plant].astype(bool)[None, :, None], hard, down)
    D = deficits(net, p, eff)
    P, n, T = D.shape
    inv = np.tile(plan.stock, (P, 1)).astype(float)
    age = np.zeros((P, n), int)
    out = np.zeros_like(D)
    q = plan.qualified.astype(bool)
    caps = np.atleast_1d(plan.capacity)
    for t in range(T):
        need = D[:, :, t].copy()
        short = need > 1e-12
        can = short & q & (age >= p.lead) & ok[:, :, t]
        if plan.own_capacity is not None:
            need -= np.where(can, np.minimum(need, plan.own_capacity), 0)
        elif caps.sum() > 0:
            left = np.tile(caps, (P, 1)).astype(float)
            order = np.argsort(np.where(can, inv / np.maximum(need, 1e-9), np.inf), axis=1)
            r = np.arange(P)
            for k in range(int(can.sum(1).max()) if can.any() else 0):
                i = order[:, k]
                g = net.group[i]
                y = np.where(can[r, i], np.minimum(need[r, i], left[r, g]), 0)
                need[r, i] -= y
                left[r, g] -= y
        z = np.minimum(need, inv)
        out[:, :, t] = need - z
        inv = np.where(short, inv - z, np.minimum(plan.stock, inv + p.refill))
        age = np.where(short, age + 1, 0)
    return out


def metrics(un):
    P, n, T = un.shape
    yearly = un.reshape(P, n, T // 12, 12).sum(3).sum(1).ravel() / (12 * n)
    k = max(1, int(round(.05 * len(yearly))))
    many = (un > .1).sum(1)
    return dict(unmet=100 * un.mean(), worst5=100 * np.sort(yearly)[-k:].mean(),
                drugs_short=many.mean(), p8=100 * (many >= 8).mean())


def empty_plan(net):
    n = len(net.drugs)
    return Plan(np.zeros(n), np.zeros(n), np.zeros(net.n_lines), np.zeros(net.n_plants))


def uniform_plan(net, p, budget):
    pl = empty_plan(net)
    pl.stock[:] = budget / (p.hold * len(net.drugs))
    return pl


def optimise(net, p, scen, budget, use=("stock", "backup", "quality"), silo=False,
             tail=0.0, max_stock=24.0, time_limit=120, gap=0.005, relax=False, fix_q=None, fix_x=None):
    """Mixed-integer programme over the sampled months.

    silo=True gives every drug an equal budget, its own backup capacity and no
    quality upgrades (an upgrade serves several drugs). tail weighs the mean of
    the worst 5 % of years against the overall mean.
    """
    down, hard, ok = scen
    P, A, T = down.shape
    n, J = len(net.drugs), net.n_plants
    D0 = deficits(net, p, down)
    pi, di, ti = np.nonzero(D0 > 1e-12)
    o = np.lexsort((ti, pi, di))
    pi, di, ti = pi[o], di[o], ti[o]
    K = len(pi)
    same = np.r_[False, (di[1:] == di[:-1]) & (pi[1:] == pi[:-1])]
    gapm = np.where(same, np.r_[0, ti[1:] - ti[:-1]] - 1, 0)
    cont = same & (gapm == 0)
    age = np.zeros(K, int)
    for k in range(1, K):
        if cont[k]:
            age[k] = age[k - 1] + 1
    # columns: stock n | q n | cap (lines or n) | x J | unmet K | y K | z K | inv K | refill K | eta, over Y | open G
    G = net.n_lines
    nc = n if silo else G
    Y = P * T // 12 if tail > 0 else 0
    off = np.cumsum([0, n, n, nc, J, K, K, K, K, K, 1 if Y else 0, Y, G])
    S, Q, C, X, U, YB, Z, I, R, ET, OV, OP = off[:-1]
    N = off[-1]
    ks = np.arange(K)
    R_, C_, V_, lo, hi = [], [], [], [], []
    row = 0

    def block(m, trip, l, h):
        nonlocal row
        for r, c, v in trip:
            R_.append(np.asarray(r) + row); C_.append(np.asarray(c)); V_.append(np.broadcast_to(v, np.shape(r)).astype(float))
        lo.append(np.broadcast_to(l, m).astype(float)); hi.append(np.broadcast_to(h, m).astype(float)); row += m
    # unmet + y + z + avoided >= deficit
    av_r, av_c, av_v = [], [], []
    soft = down & ~hard
    for a in range(A):
        idx = ks[(di == net.arc_drug[a])]
        idx = idx[soft[pi[idx], a, ti[idx]]]
        av_r.append(idx); av_c.append(np.full(len(idx), X + net.arc_plant[a])); av_v.append(np.full(len(idx), (1 + p.surge) * net.share[a]))
    lost_lin = D0[pi, di, ti]
    block(K, [(ks, U + ks, 1), (ks, YB + ks, 1), (ks, Z + ks, 1),
              (np.concatenate(av_r), np.concatenate(av_c), np.concatenate(av_v))], lost_lin, np.inf)
    # stock
    block(K, [(ks, Z + ks, 1), (ks, I + ks, -1)], -np.inf, 0)
    block(K, [(ks, I + ks, 1), (ks, S + di, -1)], -np.inf, 0)
    s = ks[same]
    m = np.arange(len(s))
    block(len(s), [(m, I + s, 1), (m, I + s - 1, -1), (m, Z + s - 1, 1), (m, R + s, -1)], -np.inf, 0)
    # backup
    usable = (age >= p.lead) & ok[pi, di, ti]
    e = ks[usable]
    m = np.arange(len(e))
    block(len(e), [(m, YB + e, 1), (m, Q + di[e], -lost_lin[e])], -np.inf, 0)   # tight: never more than the deficit
    if silo:
        block(len(e), [(m, YB + e, 1), (m, C + di[e], -1)], -np.inf, 0)
    else:
        key = (pi[e] * T + ti[e]) * G + net.group[di[e]]
        uq, inv = np.unique(key, return_inverse=True)
        block(len(uq), [(inv, YB + e, 1), (np.arange(len(uq)), C + uq % G, -1)], -np.inf, 0)
        g, i = np.arange(G), np.arange(n)
        block(G, [(g, C + g, -1), (g, OP + g, p.min_line)], -np.inf, 0)
        block(n, [(i, Q + i, 1), (i, OP + net.group, -1)], -np.inf, 0)
    # budget
    if silo:
        i = np.arange(n)
        block(n, [(i, S + i, p.hold), (i, Q + i, p.qual_cost), (i, C + i, p.cap_cost)], -np.inf, budget / n)
    else:
        block(1, [(np.zeros(n, int), S + np.arange(n), p.hold), (np.zeros(n, int), Q + np.arange(n), p.qual_cost),
                  (np.zeros(G, int), C + np.arange(G), p.cap_cost), (np.zeros(J, int), X + np.arange(J), p.upgrade_cost * net.volume)], -np.inf, budget)
    c = np.zeros(N)
    scale = 100 / (P * T * n)
    c[U:U + K] = scale * (1 - tail)
    if Y:
        yr = pi * (T // 12) + ti // 12
        block(Y, [(yr, U + ks, 100 / (12 * n)), (np.arange(Y), np.full(Y, ET), -1), (np.arange(Y), OV + np.arange(Y), -1)], -np.inf, 0)
        c[ET] = tail
        c[OV:OV + Y] = tail / (.05 * Y)
    lb, ub = np.zeros(N), np.full(N, np.inf)
    ub[S:S + n] = max_stock if "stock" in use else 0
    ub[Q:Q + n] = 1 if "backup" in use else 0
    ub[C:C + nc] = np.inf if "backup" in use else 0
    ub[X:X + J] = 1 if "quality" in use and not silo else 0
    ub[YB + ks[~usable]] = 0
    ub[OP:OP + G] = 1
    ub[R:R + K] = p.refill * gapm
    if fix_q is not None:
        lb[Q:Q + n] = ub[Q:Q + n] = fix_q
    if fix_x is not None:
        lb[X:X + J] = ub[X:X + J] = fix_x
    integ = np.zeros(N)
    if not relax:
        integ[Q:Q + n] = 1
        integ[X:X + J] = 1
        integ[OP:OP + G] = 0 if silo else 1
    M = sparse.csr_matrix((np.concatenate(V_), (np.concatenate(R_), np.concatenate(C_))), shape=(row, N))
    res = milp(c, constraints=LinearConstraint(M, np.concatenate(lo), np.concatenate(hi)), bounds=Bounds(lb, ub),
               integrality=integ, options=dict(time_limit=time_limit, mip_rel_gap=gap))
    if res.x is None:
        raise RuntimeError(res.message)
    v = res.x
    cap = v[C:C + nc]
    pl = Plan(np.maximum(v[S:S + n], 0), v[Q:Q + n].round(6), np.zeros(G) if silo else cap.copy(), v[X:X + J].round(6),
              cap.copy() if silo else None, res.message, float(res.mip_gap or 0))
    pl.objective = float(res.fun)
    return pl


def plan_for(net, p, budget, use=("stock", "backup", "quality"), silo=False, tail=0.0,
             samples=4, paths=10, years=20, seed=100, train=None, valid=None):
    """Average the relaxed plans of several samples, then pick the yes/no cut-off
    and the size of the backup line on a separate validation sample.

    train: Params used to draw the training failures (default p).
    """
    train = train or p
    pls = [optimise(net, p, scenarios(net, train, paths, years, seed + k), budget, use=use, silo=silo,
                    tail=tail, relax=True, time_limit=600) for k in range(samples)]
    n = len(net.drugs)
    st = np.mean([a.stock for a in pls], 0)
    q = np.mean([a.qualified for a in pls], 0)
    x = np.mean([a.upgraded for a in pls], 0)
    cap = np.mean([a.capacity if not silo else a.own_capacity for a in pls], 0)
    if valid is None:
        valid = scenarios(net, train, 60, years, seed + 900)
    score = lambda pl: (lambda m: (1 - tail) * m["unmet"] + tail * m["worst5"])(metrics(simulate(pl, net, p, valid)))
    best = None
    G = net.n_lines
    keeps = [np.array([(k >> g) & 1 for g in range(G)], bool) for k in range(1, 2 ** G)] if not silo else [np.ones(G, bool)]
    for cq in ((2,) if "backup" not in use else (.1, .25, .45, .7, 2)):
        for cx in ((2,) if silo or "quality" not in use or x.max() < .05 else (.2, .5, .8, 2)):
            X = (x >= cx).astype(float)
            for keep in (keeps[-1:] if cq == 2 else keeps):
                Q = ((q >= cq) & keep[net.group]).astype(float)
                for f in ((1,) if cq == 2 else (.7, 1, 1.4)):
                    if silo:
                        C = cap * f * Q
                        left = budget / n - p.qual_cost * Q - p.cap_cost * C
                        if (left < -1e-9).any():
                            continue
                        pl = Plan(np.maximum(left, 0) / p.hold, Q, np.zeros(G), X, C)
                    else:
                        used = np.array([Q[net.group == g].any() for g in range(G)])
                        C = np.where(used, np.maximum(cap * f, p.min_line), 0.0)
                        left = budget - p.qual_cost * Q.sum() - p.cap_cost * C.sum() - p.upgrade_cost * net.volume @ X
                        if left < -1e-9:
                            continue
                        base = st if st.sum() > 1e-6 else np.ones(n)
                        pl = Plan(base * max(left, 0) / (p.hold * base.sum()) * ("stock" in use), Q, C, X)
                    v = score(pl)
                    if best is None or v < best[0]:
                        best = (v, pl)
    pl = best[1]
    pl.bound = float(np.mean([a.objective for a in pls]))
    return pl


def load(path_pairs, path_short):
    rows = [dict(r) for r in csv.DictReader(open(path_pairs, encoding="utf-8"))]
    names = {r["drug"] for r in rows}
    out = set()
    for r in csv.DictReader(open(path_short, encoding="utf-8")):
        if r["limited_or_unavailable"] != "1":
            continue
        d = r["drug"]
        c = [d] if d in names else [m for m in names if m.split(" ")[0] == d.split(" ")[0] and " + " not in m]
        if len(c) == 1:
            out.add(c[0])
    return rows, sorted(out)
