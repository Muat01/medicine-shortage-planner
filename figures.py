"""Draws docs/shared_makers.png and docs/plans.png from results/."""
import json, pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = pathlib.Path(__file__).parent
G, Y, S = "#17805A", "#9A7415", "#6B7772"
plt.rcParams.update({"font.size": 8, "axes.labelsize": 9, "axes.spines.top": False, "axes.spines.right": False, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
                     "legend.frameon": False, "savefig.dpi": 300, "savefig.bbox": "tight", "font.family": "DejaVu Sans"})
SHORT = {"Hikma Farmaceutica (Portugal)": "Hikma Portugal", "Mylan Laboratories India": "Mylan India", "OneSource (Stelis/Steriscience)": "OneSource"}


def letter(ax, l, dx, dy):
    ax.text(dx, dy, l, transform=ax.transAxes, fontsize=10, fontweight="bold")


def makers(D):
    fig = plt.figure(figsize=(6.6, 4.9), layout="constrained")
    gs = fig.add_gridspec(2, 2, width_ratios=[1.05, 1])
    a, b, c = fig.add_subplot(gs[:, 0]), fig.add_subplot(gs[0, 1]), fig.add_subplot(gs[1, 1])
    top = D["largest"][::-1]
    n = range(len(top))
    a.barh(n, [t["drugs"] for t in top], color="#C9D3CF", edgecolor="#5B6B65", hatch="///", lw=.5, label="inferred from seller")
    a.barh(n, [t["named"] for t in top], color=G, label="named on label")
    a.set_yticks(n, [SHORT.get(t["maker"], t["maker"]) for t in top])
    a.set(xlabel="Different generic injectables", xlim=(0, 175), ylim=(-.7, len(top) - .3))
    a.legend(loc="lower center", bbox_to_anchor=(.45, 1))
    for off, k, m, col, l in ((-.12, "recalls_fda", "o", G, "each FDA event"), (.12, "recalls_merged", "s", Y, "merged within 30 days")):
        for i, w in enumerate(("process", "product")):
            v = D[k][w]
            b.errorbar(100 * v["share"], i + off, xerr=[[100 * (v["share"] - v["low"])], [100 * (v["high"] - v["share"])]], fmt=m, color=col, ms=5, capsize=2, label=l if not i else None)
    b.set_yticks([0, 1], ["Process-\nwide", "Product-\nspecific"])
    b.set(ylim=(1.5, -.5), xlim=(0, 40), xlabel="Recalls with 2+ drugs (%, 95% CI)")
    b.legend(loc="lower center", bbox_to_anchor=(.45, 1))
    for i, k in enumerate(("cluster", "cluster_without_largest")):
        v = D[k]
        c.plot([v["low"], v["high"]], [i, i], color="#8A9691", lw=6, solid_capstyle="butt", label="95% range if random" if not i else None)
        c.plot(v["ratio"], i, "D", color=G, ms=6, label="observed" if not i else None)
    c.axvline(1, color="k", lw=.6, ls=":")
    c.set_yticks([0, 1], ["All\nsellers", "Without\nFresenius"])
    c.set(ylim=(1.5, -.5), xlim=(.6, 1.6), xlabel="Drugs short together at a seller\n(random = 1)")
    c.legend(loc="lower center", bbox_to_anchor=(.45, 1))
    letter(a, "a", -.3, 1.05); letter(b, "b", -.2, 1.12); letter(c, "c", -.2, 1.12)
    fig.savefig(HERE / "docs/shared_makers.png"); plt.close(fig)


CASES = [("Line costs half", "backup line x0.5"), ("Line costs double", "backup line x2"), ("Line costs 4 times", "backup line x4"), ("Approval costs 3 times", "qualification x3"),
         ("Line ready in 1 month", "backup in 1 month"), ("Line ready in 6 months", "backup in 6 months"), ("Line ready in 12 months", "backup in 12 months"), ("Ordinary drugs need 3 lines", "ordinary drugs need 3 lines"),
         ("Stock costs 20% a year", "holding cost 20 %"), ("Equal market shares", "equal market shares"), ("Other makers cannot add output", "no surge"), ("Repairs take 6.4 months", "repairs 6.4 months"),
         ("No plant stops shared", "no shared stops"), ("All plant stops shared", "all stops shared"), ("Upgrades cost 1% of sales", "upgrade cost 1 %")]


def plans(N):
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.9, 4.5), layout="constrained", width_ratios=[1, 1.02])
    B = sorted(N["budgets"])
    for k, c, m, ls, l in (("uniform", S, "s", "--", "Same stock for every drug"), ("one_by_one", Y, "^", ":", "Each drug on its own"), ("joint", G, "o", "-", "One plan, shared line")):
        v = [N["none"]] + [N["budgets"][x][k] for x in B]
        a.errorbar([0] + [100 * float(x) for x in B], [x[0] for x in v], yerr=[[x[0] - x[1] for x in v], [x[2] - x[0] for x in v]], color=c, marker=m, ls=ls, ms=5, capsize=2, label=l)
    a.set(xlabel="Budget (% of yearly drug spending)", ylabel="Demand not met (%)", ylim=(0, 6), xlim=(-.7, 19))
    a.grid(axis="y", lw=.4, color="#DDE3E0")
    a.legend(loc="lower center", bbox_to_anchor=(.45, 1))
    rows = [("Base case", [N["budgets"][x]["change"] for x in ("0.05", "0.10")])] + [(l, [N["cases"].get(f"{c} @ {x}", {}).get("change") for x in ("0.05", "0.10")]) for l, c in CASES]
    for i, (_, vs) in enumerate(rows):
        for v, col, m, l, off in zip(vs, (G, Y), "os", ("5% budget", "10% budget"), (-.13, .13)):
            if v:
                b.errorbar(v[0], i + off, xerr=[[v[0] - v[1]], [v[2] - v[0]]], fmt=m, color=col, ms=4, capsize=1.5, label=l if not i else None)
    b.axvline(0, color="k", lw=.7)
    b.set_yticks(range(len(rows)), [r[0] for r in rows])
    b.set(ylim=(len(rows) - .4, -.6), xlim=(-80, 4), xlabel="Change in unmet demand against\nsame stock for every drug (%)")
    b.legend(loc="lower center", bbox_to_anchor=(.4, 1), ncols=2)
    letter(a, "a", -.14, 1.1); letter(b, "b", -.72, 1.03)
    fig.savefig(HERE / "docs/plans.png"); plt.close(fig)


if __name__ == "__main__":
    (HERE / "docs").mkdir(exist_ok=True)
    makers(json.loads((HERE / "results/data_numbers.json").read_text()))
    plans(json.loads((HERE / "results/model_numbers.json").read_text()))
