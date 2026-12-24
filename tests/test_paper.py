"""The main numbers in the paper and the README must match results/."""
import json, pathlib
import pytest

H = pathlib.Path(__file__).resolve().parents[1]
N = json.loads((H / "results/model_numbers.json").read_text())
D = json.loads((H / "results/data_numbers.json").read_text())
PAPER, README = (H / "paper/paper.tex").read_text(), (H / "README.md").read_text()
B = N["budgets"]
ci = lambda v: f"{v[0]:.2f} ({v[1]:.2f}--{v[2]:.2f})"


@pytest.mark.parametrize("b", B)
def test_result_table(b):
    row = next(l for l in PAPER.splitlines() if l.startswith(f"{round(100 * float(b))}\\% &"))
    for k in ("uniform", "one_by_one", "joint"):
        assert ci(B[b][k]) in row
    assert f"& {B[b]['on_line']} &" in row


@pytest.mark.parametrize("b", B)
def test_readme_table(b):
    row = next(l for l in README.replace("**", "").splitlines() if l.startswith(f"| {round(100 * float(b))}%"))
    assert f"{B[b]['uniform'][0]:.1f}%" in row and f"{B[b]['joint'][0]:.1f}%" in row


def test_headlines():
    r = lambda c: -round(N["cases"][c]["change"][0])
    assert -round(B["0.05"]["change"][0]) == 24 and -round(B["0.10"]["change"][0]) == 59
    assert -round(N["joint10_vs_six_months"][0]) == 42
    assert [r(f"{c} @ 0.05") for c in ("backup line x4", "qualification x3", "backup in 12 months")] == [1, 1, 2]
    assert [r(f"{c} @ 0.10") for c in ("backup line x4", "qualification x3", "backup in 12 months")] == [27, 10, 15]
    assert all(N["cases"][f"{c} @ 0.10"]["joint"] > B["0.18"]["uniform"][0] for c in ("backup line x4", "qualification x3", "backup in 12 months"))
    assert all(abs(x["ignoring_sharing"][0] - x["joint"][0]) < .1 for x in B.values())


def test_data_numbers():
    assert (D["labels"], D["drugs"], D["makers"], D["two_sellers_known"], D["fewer_makers"], D["one_maker"]) == (2960, 337, 142, 60, 19, 3)
    assert D["sources"] == {"named": 1764, "seller assumed maker": 597, "unknown": 599}
    assert round(100 * D["top10_share"]) == 55
    f, m = D["recalls_fda"], D["recalls_merged"]
    assert [round(100 * f[k]["share"]) for k in ("all", "process", "product")] == [10, 21, 5]
    assert [round(100 * m[k]["share"]) for k in ("process", "product")] == [26, 16]
    assert round(m["process"]["drugs_in_multi"], 2) == .53


def test_model_uses_the_shared_part_from_the_data():
    import sys
    sys.path.insert(0, str(H))
    from shortage_model import Params
    assert Params().shared == round(D["recalls_merged"]["process"]["drugs_in_multi"], 2)
