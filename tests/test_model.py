import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from dataclasses import replace
import numpy as np, pytest
from shortage_model import *

def net_of(n=1, plants=None, share=None):
    plants = plants if plants is not None else list(range(n))
    return Network([f"d{i}" for i in range(n)], np.arange(n), np.array(plants), np.ones(n), max(plants) + 1)

P0 = Params(surge=0, min_line=0.2, backup_fails=False)

def test_lean_chain_matches_tucker_2022():
    """One maker, no protection: Tucker and Daskin report about 10 % shortage."""
    n = net_of(1)
    un = simulate(empty_plan(n), n, P0, scenarios(n, P0, 400, 100, 1))
    assert 9 < metrics(un)["unmet"] < 11

def test_halving_plant_and_line_rates_only_partly_helps():
    n = net_of(1); s = scenarios(n, P0, 400, 100, 1); pl = empty_plan(n); pl.upgraded[:] = 1
    a, b = metrics(simulate(empty_plan(n), n, P0, s))["unmet"], metrics(simulate(pl, n, P0, s))["unmet"]
    assert a * .6 < b < a

def fixed(D, n):
    """one drug per arc; down pattern given"""
    d = np.array(D, bool)[None]
    return d, d.copy(), np.ones((1, len(n.drugs), d.shape[2]), bool)

def test_stock_by_hand():
    n = net_of(1); pl = empty_plan(n); pl.stock[:] = 2
    un = simulate(pl, n, P0, fixed([[0, 1, 1, 1, 1, 0, 0, 1, 0, 0, 0, 0]], n))
    # 2 months covered, 2 missed, 0.5 rebuilt, next gap half covered
    assert un[0, 0].tolist() == [0, 0, 0, 1, 1, 0, 0, .5, 0, 0, 0, 0]

def test_backup_waits_for_lead_time_and_is_shared():
    n = net_of(2, [0, 0]); pl = empty_plan(n); pl.qualified[:] = 1; pl.capacity = np.array([1.])
    x = [1] * 6 + [0] * 6
    un = simulate(pl, n, P0, fixed([x, x], n))
    assert un[0].sum(0).tolist() == [2, 2, 2, 1, 1, 1] + [0] * 6

def test_surge():
    n = Network(["a"], np.array([0, 0]), np.array([0, 1]), np.array([.5, .5]), 2)
    d = deficits(n, Params(surge=.2), np.array([[[1], [0]]], bool))
    assert d[0, 0, 0] == pytest.approx(.4)

def test_shared_stops_keep_each_drugs_own_risk():
    n = net_of(6, [0] * 6)
    r = [metrics(simulate(empty_plan(n), n, P0, scenarios(n, replace(P0, shared=s), 600, 60, 3))) for s in (0, 1)]
    assert r[0]["unmet"] == pytest.approx(r[1]["unmet"], rel=.06)
    assert r[1]["worst5"] > 1.1 * r[0]["worst5"]

def test_stock_only_result_does_not_depend_on_sharing():
    n = net_of(6, [0] * 6); pl = uniform_plan(n, P0, 6 * P0.hold * 4)
    r = [metrics(simulate(pl, n, replace(P0), scenarios(n, replace(P0, shared=s), 800, 60, 4)))["unmet"] for s in (0, 1)]
    assert r[0] == pytest.approx(r[1], rel=.08)

def test_budget_respected_and_optimum_beats_uniform_on_its_sample():
    n = net_of(5, [0, 0, 0, 1, 1]); s = scenarios(n, P0, 4, 20, 5); b = 6.0
    pl = optimise(n, P0, s, b)
    assert sum(cost(pl, n, P0).values()) <= b + 1e-6
    assert metrics(simulate(pl, n, P0, s))["unmet"] < metrics(simulate(uniform_plan(n, P0, b), n, P0, s))["unmet"]

def test_programme_is_a_lower_bound_and_close_to_the_simulator():
    n = net_of(5, [0, 0, 0, 1, 1]); s = scenarios(n, P0, 4, 20, 6)
    pl = optimise(n, P0, s, 6.0); sim = metrics(simulate(pl, n, P0, s))["unmet"]
    assert pl.objective <= sim + 1e-6
    assert sim <= pl.objective * 1.15 + .05

def test_more_money_never_hurts():
    n = net_of(4, [0, 0, 1, 1]); s = scenarios(n, P0, 4, 20, 7)
    o = [optimise(n, P0, s, b).objective for b in (0, 2, 5, 9)]
    assert all(x >= y - .02 for x, y in zip(o, o[1:]))

def test_silo_budget_per_drug():
    n = net_of(3); s = scenarios(n, P0, 3, 20, 8); pl = optimise(n, P0, s, 6.0, silo=True)
    each = P0.hold * pl.stock + P0.qual_cost * pl.qualified + P0.cap_cost * pl.own_capacity
    assert (each <= 2 + 1e-6).all() and pl.upgraded.sum() == 0

@pytest.mark.parametrize("kw", [{}, dict(silo=True), dict(use=("stock",)), dict(use=("stock", "quality"))])
def test_final_plans_respect_the_budget(kw):
    n = net_of(5, [0, 0, 0, 1, 1])
    pl = plan_for(n, P0, 6.0, samples=2, paths=3, **kw)
    assert sum(cost(pl, n, P0).values()) == pytest.approx(6.0, abs=1e-6)
    assert set(np.unique(pl.qualified)) <= {0, 1} and set(np.unique(pl.upgraded)) <= {0, 1}

def test_lines_are_not_shared_across_groups():
    n = net_of(2, [0, 0]); n.group = np.array([0, 1])
    pl = empty_plan(n); pl.qualified[:] = 1; pl.capacity = np.array([1., 0.])
    x = [1] * 12
    un = simulate(pl, n, replace(P0, lead=0), fixed([x, x], n))
    assert un[0, 0].sum() == 0 and un[0, 1].sum() == 12

def test_backup_that_is_down_delivers_nothing():
    n = net_of(1); pl = empty_plan(n); pl.qualified[:] = 1; pl.capacity = np.array([1.])
    d, h, ok = fixed([[1] * 12], n); ok[0, 0, 3:6] = False
    assert simulate(pl, n, replace(P0, lead=0), (d, h, ok))[0, 0].tolist() == [0] * 3 + [1] * 3 + [0] * 6

def test_open_line_has_a_minimum_size():
    n = net_of(5, [0, 0, 0, 1, 1]); p = replace(P0, min_line=1.0)
    pl = plan_for(n, p, 8.0, samples=2, paths=3)
    assert pl.capacity[0] == 0 or pl.capacity[0] >= 1

def test_programme_and_simulator_agree_when_the_backup_can_fail():
    n = net_of(5, [0, 0, 0, 1, 1]); p = replace(P0, backup_fails=True); s = scenarios(n, p, 4, 20, 6)
    pl = optimise(n, p, s, 6.0); sim = metrics(simulate(pl, n, p, s))["unmet"]
    assert pl.objective <= sim + 1e-6 and sim <= pl.objective * 1.15 + .05
