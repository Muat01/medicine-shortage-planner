"""Everything the paper says about the FDA tables; writes results/data_numbers.json."""
import collections, csv, json, pathlib, re
from datetime import date
import numpy as np

HERE = pathlib.Path(__file__).parent
read = lambda n: list(csv.DictReader(open(HERE / "data" / n, encoding="utf-8")))
key = lambda f: re.sub(r"[^a-z]", "", re.sub(r"\b(inc|llc|ltd|limited|usa|us|corporation|company|co|private|pharmaceuticals?|pharma|health)\b", "", f.lower()))[:14]


def merged_recalls(rows, days=30):
    """Join recalls of one firm and one kind that start within 30 days of each other."""
    out = []
    rows = sorted(rows, key=lambda r: (re.sub(r"[^a-z]", "", r["firm"].lower())[:8], r["first_date"], r["event_id"]))
    for r in rows:
        f, d, s = re.sub(r"[^a-z]", "", r["firm"].lower())[:8], date.fromisoformat(r["first_date"]), set(r["drugs"].split("; "))
        if out and out[-1]["f"] == f and (d - out[-1]["d"]).days <= days and out[-1]["p"] == r["process_wide"]:
            out[-1]["s"] |= s
            out[-1]["d"] = d
        else:
            out.append(dict(f=f, d=d, p=r["process_wide"], s=set(s)))
    return [(o["p"] == "1", len(o["s"])) for o in out]


def share_multi(k, rng):
    k = np.asarray(k)
    b = [np.mean(rng.choice(k, len(k)) > 1) for _ in range(4000)]
    return dict(events=len(k), share=float((k > 1).mean()), low=float(np.percentile(b, 2.5)), high=float(np.percentile(b, 97.5)),
                mean=float(k.mean()), max=int(k.max()), drugs_in_multi=float(k[k > 1].sum() / k.sum()))


def clustering(S, rng, drop="", n=10000):
    """Pairs of drugs short at the same seller, against shuffles of sellers within each drug."""
    D = collections.defaultdict(list)
    for x in S:
        if not drop or drop not in x["seller"]:
            D[x["drug"], x["seller"]].append(int(x["limited_or_unavailable"]))
    ks = list(D)
    y = np.array([np.mean(D[k]) >= .5 for k in ks], int)
    by = lambda j: [np.array(v) for v in (lambda g: g.values())(_group([k[j] for k in ks]))]
    drugs, sellers = by(0), by(1)
    stat = lambda v: sum(v[g].sum() * (v[g].sum() - 1) / 2 for g in sellers)
    o, z = stat(y), np.empty(n)
    for i in range(n):
        v = y.copy()
        for g in drugs:
            v[g] = rng.permutation(v[g])
        z[i] = stat(v)
    return dict(ratio=float(o / z.mean()), p=float((1 + (z >= o).sum()) / (n + 1)), low=float(np.percentile(z, 2.5) / z.mean()), high=float(np.percentile(z, 97.5) / z.mean()))


def _group(v):
    g = collections.defaultdict(list)
    for i, x in enumerate(v):
        g[x].append(i)
    return g


def run():
    rng = np.random.default_rng(7)
    L, S, R = read("drug_maker.csv"), read("current_shortage_records.csv"), read("recall_events.csv")
    M, port, named = (collections.defaultdict(list), collections.defaultdict(set), collections.defaultdict(set))
    for r in L:
        M[r["drug"]].append(r)
        if r["maker"]:
            port[r["maker"]].add(r["drug"])
        if r["maker_source"] == "named":
            named[r["maker"]].add(r["drug"])
    size = sorted(((len(v), k) for k, v in port.items()), reverse=True)
    full = [v for v in M.values() if all(r["maker"] for r in v) and len({key(r["seller"]) for r in v}) > 1]
    nm = lambda v: len({r["maker"] for r in v})
    single = [(r["process_wide"] == "1", int(r["n_drugs"])) for r in R]
    merged = merged_recalls(R)
    out = dict(labels=len(L), drugs=len(M), makers=len(port), sources=dict(collections.Counter(r["maker_source"] for r in L)),
               top10_share=sum(a for a, _ in size[:10]) / sum(a for a, _ in size), largest=[dict(maker=k, drugs=n, named=len(named[k])) for n, k in size[:14]],
               one_seller=sum(len({key(r["seller"]) for r in v}) == 1 for v in M.values()),
               two_sellers_known=len(full), fewer_makers=sum(nm(v) < len({key(r["seller"]) for r in v}) for v in full), one_maker=sum(nm(v) == 1 for v in full),
               shortage_records=len(S), short_drugs=len({r["drug"] for r in S if r["limited_or_unavailable"] == "1"}),
               cluster=clustering(S, rng), cluster_without_largest=clustering(S, rng, "Fresenius"))
    for n, v in (("fda", single), ("merged", merged)):
        out["recalls_" + n] = {k: share_multi([c for p, c in v if f(p)], rng) for k, f in (("all", lambda p: True), ("process", lambda p: p), ("product", lambda p: not p))}
    return out


if __name__ == "__main__":
    o = run()
    (HERE / "results/data_numbers.json").write_text(json.dumps(o, indent=1, ensure_ascii=False))
    print(json.dumps({k: v for k, v in o.items() if k != "largest"}, indent=1))
