"""Rebuilds the three tables in data/ from the public openFDA service (CC0).

    python build_data.py [output folder]

openFDA changes every day, so a new run gives slightly different counts from the
tables in this repository, which were downloaded on 24 December 2026.
"""
import collections, csv, json, pathlib, re, sys, time, urllib.request
from datetime import datetime

API = "https://api.fda.gov/drug/"
INJECT = re.compile(r"inject|intraven|\bvial|syringe|infusion|ampul", re.I)
SALT = re.compile(r"\b(hydrochloride|dihydrochloride|sodium|potassium|sulfate|acetate|phosphate|mesylate|tartrate|bitartrate|citrate|maleate|succinate|besylate|besilate|calcium|disodium|monohydrate|dihydrate|trihydrate|anhydrous|hydrate|hemihydrate|heptahydrate|hydrobromide|bromide|chloride|nitrate|lactate|fumarate|gluconate|tromethamine|trometamol|decanoate|valerate|pentahydrate|sesquihydrate|hexahydrate|meglumine|edisylate|mesilate|tosylate|methylsulfate|hemisuccinate|unspecified form)\b", re.I)
WHOLE = re.compile(r"^(sodium|potassium|calcium|magnesium|zinc|ammonium|water|dextrose|selen)", re.I)
REPACK = re.compile(r"HF Acquisition|Medical Purchasing|Henry Schein|REMEDYREPACK|ProPharma Dist|Sportpharm|Asclemed|Cardinal Health 107|A-S Medication|Bryant Ranch|Proficient Rx|General Injectables|Direct_?Rx|Quality Care|McKesson|NuCare|Preferred Pharm|PD-Rx|Northwind|Enovachem|Safecor|Lake Erie Medical|Unit Dose|Physicians Total|Cantrell|SOLA Pharm|Medvantx|RightValue|Shopko", re.I)
NOT_MAKER = re.compile(r"compound|infusion serv|specialty pharmacy|QuVa|SCA Ph|Leiters|Nephron S|McKesson|Cardinal|RightValue|Major Ph", re.I)
PET = re.compile(r"fludeoxyglucose|F-?18|N-?13|ammonia|sodium fluoride|choline C|technetium|rubidium|gallium|flotufolastat|florbeta", re.I)
PHRASE = re.compile(r"(manufactured\s*(?:and\s+\w+\s+)?(?:by|at|in|for)\b|mfd\.?\s*(?:by|for)|made in\b|product of\b|distributed by|marketed by|mfg\.?\s*by)", re.I)
BY = re.compile(r"^(?:manufactured\s*(?:and\s+\w+\s+)?(?:by|at)|mfd\.?\s*by|mfg\.?\s*by)\s*:?\s*(.{3,110})", re.I)
STOP = re.compile(r"\s*(?:,|\(|\bfor\b|\bdistributed\b|\bmanufactured\b|\bmade in\b|\bmfd\b|\bpackage\b|\bprincipal\b|\bSurvey\b|\bPlot\b|\bunit\b|\bNo\.|\d|:|;|®|©|\brevised\b|\bmarketed\b|\bUSA\b|\bIndia\b|\bto report\b|\bat\b|\bLimited\b|\bLtd\b|\bInc\b|\bLLC\b|\bGmbH\b|\bS\.p\.A|\bSpA\b|\bCorp|\bCo\.)", re.I)
# names on labels -> one name per company
SAME = [("gland", "Gland Pharma"), ("hikma farma", "Hikma Farmaceutica (Portugal)"), ("west-ward", "Hikma US"), ("hikma", "Hikma US"), ("eugia", "Eugia (Aurobindo)"), ("aurobindo", "Eugia (Aurobindo)"), ("amneal", "Amneal"), ("mylan inst", "Mylan Institutional Galway"), ("mylan lab", "Mylan Laboratories India"), ("qilu", "Qilu"), ("nanjing king", "Nanjing King-Friend"), ("kindos", "Nanjing King-Friend"), ("fresenius", "Fresenius Kabi"), ("lake zurich", "Fresenius Kabi"), ("onesource", "OneSource (Stelis/Steriscience)"), ("stelis", "OneSource (Stelis/Steriscience)"), ("steriscience", "OneSource (Stelis/Steriscience)"), ("brooks ster", "OneSource (Stelis/Steriscience)"), ("caplin", "Caplin"), ("msn", "MSN"), ("aspiro", "Aspiro/Hetero"), ("hetero", "Aspiro/Hetero"), ("hainan poly", "Poly Pharm"), ("zhejiang poly", "Poly Pharm"), ("alembic", "Alembic"), ("intas", "Intas/Accord"), ("emcure", "Emcure"), ("micro labs", "Micro Labs"), ("zydus", "Zydus"), ("cadila", "Zydus"), ("sandoz", "Sandoz"), ("lek d", "Sandoz"), ("thymoorgan", "Thymoorgan"), ("baxter", "Baxter"), ("sun pharma", "Sun Pharma"), ("dr. reddy", "Dr. Reddy's"), ("american regent", "American Regent"), ("cipla", "Cipla"), ("istituto biochimico", "IBI Lorenzini"), ("biological e", "Biological E"), ("jiangsu hengrui", "Hengrui"), ("steril-gene", "Steril-Gene"), ("immacule", "Immacule"), ("hospira", "Hospira (Pfizer)"), ("maiva", "Maiva"), ("ningbo", "Ningbo Shuangcheng")]
# large sellers taken to make their own product where the label names no maker (an assumption)
OWN = [("Fresenius Kabi", "Fresenius Kabi"), ("Hospira", "Hospira (Pfizer)"), ("Pfizer", "Hospira (Pfizer)"), ("Caplin", "Caplin"), ("Zydus", "Zydus"), ("Hikma", "Hikma US"), ("American Regent", "American Regent"), ("Baxter", "Baxter"), ("B. Braun", "B. Braun"), ("International Medication", "IMS (Amphastar)"), ("Par ", "Par Sterile"), ("Endo", "Par Sterile"), ("Dr", "Dr. Reddy's"), ("Gland", "Gland Pharma"), ("Eugia", "Eugia (Aurobindo)"), ("AuroMedics", "Eugia (Aurobindo)"), ("Exela", "exela pharma sciences"), ("Mylan Inst", "Mylan (site not stated)"), ("Sandoz", "Sandoz"), ("Teva", "Teva")]
QUALITY = re.compile(r"steril|cgmp|gmp|particulate|contamin|microb|endotox|foreign|glass|impurit|degrad|potency|assay|dissol|subpot|superpot|crystal|precipit|out of spec|OOS|stability", re.I)
PROCESS = re.compile(r"assurance of steril|steril\w* assurance|cgmp|gmp dev|non-?steril", re.I)
NDC = re.compile(r"\b(\d{4,5}-\d{3,4}(?:-\d{1,2})?)\b")
BRAND = {"cleocin": "clindamycin", "cleocin (clindamycin": "clindamycin", "xylocaine (lidocaine hcl": "lidocaine", "lidocaine hcl": "lidocaine", "% bicarbonate": "sodium bicarbonate"}


def get(url):
    for a in range(5):
        try:
            with urllib.request.urlopen(url, timeout=90) as r:
                return json.load(r)
        except Exception as e:
            err = e
            time.sleep(3 * (a + 1))
    raise err


def pages(endpoint, query, size=1000):
    skip, total = 0, 1
    while skip < total and skip <= 25000:
        d = get(f"{API}{endpoint}.json?{'search=' + query + '&' if query else ''}limit={size}&skip={skip}")
        total = d["meta"]["results"]["total"]
        yield from d["results"]
        skip += size


def drug_name(substances):
    out = [s.lower() if WHOLE.match(s) else re.sub(r"\s+", " ", SALT.sub("", s)).strip(" ,").lower() for s in substances]
    return " + ".join(sorted(set(out))) or " + ".join(sorted(s.lower() for s in substances))


def short_name(text):
    n = re.sub(r"\(.*?\)|\d[\w.%/]*", " ", text.lower())
    n = re.sub(r"\b(injections?|for|usp|emulsion|solution|suspension|preservative|free|single|dose|vials?|in|and)\b", " ", n)
    n = n if WHOLE.match(n.strip()) else SALT.sub(" ", n)
    return re.sub(r"\s+", " ", n).strip(" ,;-")


def named_maker(snippets):
    for t in snippets:
        m = BY.match(t)
        if m:
            n = STOP.split(m.group(1).strip(" .:-"))[0].strip(" .:-,").lower()
            if 2 < len(n) < 60 and not n.startswith("chemical synthesis"):
                return next((v for k, v in SAME if k in n), n)


def labels():
    q = "openfda.application_number:ANDA*+AND+openfda.route:(intravenous+intramuscular+subcutaneous+epidural+intrathecal+infiltration+perineural)"
    rows, ndc_maker = [], {}
    for r in pages("label", q, 100):
        o = r["openfda"]
        seller = (o.get("manufacturer_name") or ["?"])[0]
        if REPACK.search(seller) or o.get("is_original_packager") != [True] or not o.get("substance_name"):
            continue
        drug = drug_name(o["substance_name"])
        if PET.search(drug) or PET.search((o.get("generic_name") or [""])[0]):
            continue
        snip = []
        for k, v in r.items():
            if isinstance(v, list) and v and isinstance(v[0], str) and not k.endswith("_table"):
                t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", " ".join(v)))
                snip += [t[m.start():m.end() + 130] for m in PHRASE.finditer(t)]
        maker, how = named_maker(list(dict.fromkeys(snip))[:14]), "named"
        if not maker:
            maker = next((v for k, v in OWN if seller.startswith(k)), "")
            how = "seller assumed maker" if maker else "unknown"
        rows.append([drug, seller, maker, how, r.get("set_id")])
        for n in o.get("product_ndc") or []:
            ndc_maker[n] = maker
    return sorted(rows, key=lambda r: (r[0], r[1])), ndc_maker


def shortages(ndc_maker):
    out = []
    for r in pages("shortages", ""):
        a = r.get("availability")
        if r["status"] == "Current" and "Injection" in str(r.get("dosage_form")) and a:
            p = "-".join((r.get("package_ndc") or "").split("-")[:2])
            out.append([short_name(r["generic_name"]), r["company_name"], ndc_maker.get(p, ""), p, int(not a.startswith("Available")), r["initial_posting_date"]])
    return out


def recalls():
    code = lambda n: n.split("-")[0].lstrip("0")
    approved = {code(r["product_ndc"]) for r in pages("ndc", "dosage_form:injection") if r.get("marketing_category") in ("ANDA", "NDA", "BLA", "NDA AUTHORIZED GENERIC")}
    ev = {}
    for d in pages("enforcement", "report_date:[20150101+TO+20261231]"):
        t, why, firm = d["product_description"], d.get("reason_for_recall") or "", d["recalling_firm"]
        n = NDC.findall(t + " " + (d.get("code_info") or ""))
        if not INJECT.search(t) or not QUALITY.search(why) or not n or code(n[0]) not in approved or REPACK.search(firm) or NOT_MAKER.search(firm):
            continue
        e = ev.setdefault(d["event_id"], dict(drugs=set(), process=False, firm=firm, date=d["recall_initiation_date"]))
        nm = short_name(re.split(r"inject|,|\bin \d|\bUSP|;", t.strip(), flags=re.I)[0])[:40]
        e["drugs"].add(BRAND.get(nm, nm))
        e["process"] |= bool(PROCESS.search(why))
    return [[i, datetime.strptime(e["date"], "%Y%m%d").date(), e["firm"], int(e["process"]), len(e["drugs"]), "; ".join(sorted(e["drugs"]))] for i, e in sorted(ev.items(), key=lambda x: x[1]["date"])]


def write(path, head, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(head)
        w.writerows(rows)
    print(path, len(rows))


if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).parent / "data")
    out.mkdir(parents=True, exist_ok=True)
    lab, ndc_maker = labels()
    write(out / "drug_maker.csv", ["drug", "seller", "maker", "maker_source", "label_set_id"], lab)
    write(out / "current_shortage_records.csv", ["drug", "seller", "maker", "product_ndc", "limited_or_unavailable", "first_posted"], shortages(ndc_maker))
    write(out / "recall_events.csv", ["event_id", "first_date", "firm", "process_wide", "n_drugs", "drugs"], recalls())
