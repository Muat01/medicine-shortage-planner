# Medicine Shortage Planner

[![tests](https://github.com/Muat01/medicine-shortage-planner/actions/workflows/tests.yml/badge.svg)](https://github.com/Muat01/medicine-shortage-planner/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-22C98A.svg)](LICENSE)

**With a fixed budget, should we stock more of every drug or pay for one backup line that many drugs share?** This project answers it for 39 injectables that are short in the United States today, with an optimisation model, a separate simulator and real drug-maker data from public labels.

**[Read the paper (PDF)](paper/paper.pdf)** · [Literature review](docs/literature-review.md)

![Unmet demand by plan and budget, and how the gain changes with the assumptions](docs/plans.png)

## Results

Share of demand that is not met:

| Budget (of yearly drug spending) | Same stock for every drug | One plan with a shared line |
|---|---:|---:|
| 0% | 5.6% | 5.6% |
| 2% | 4.4% | 4.4% |
| 5% | 3.6% | 2.8% |
| **10%** | **2.8%** | **1.1%** |
| 15% | 2.2% | 0.4% |
| 18% (six months of stock for every drug) | 1.9% | 0.2% |

- **Sharing beats stocking.** At 10% of spending, the shared plan leaves 42% less unmet demand than six months of stock for every drug, which costs 18%.
- **My first idea was wrong.** I expected that knowing which drugs fail together would matter. It changes the plan very little. The gain comes from sharing the line.
- **Cost decides.** At a 5% budget the gain vanishes if the line costs four times more, approvals cost three times more, or the line needs a year to start. At 10% it shrinks to 27%, 10% and 15%.

![Drugs per maker, recalls that hit several drugs, and shortages at the same seller](docs/shared_makers.png)

## What is real and what is assumed

| Real or published | Assumed by me |
|---|---|
| Who sells each drug, and who makes it where the label says so (openFDA) | The maker, on 20% of labels, from the seller's name |
| Which injectables are short now (openFDA) | Equal price and demand for all drugs, and market shares |
| Failure and repair times (Tucker and Daskin 2022) | How a company's drugs are split over its plants |
| How often a recall covers several drugs (openFDA) | Line ready in 3 months, other makers can add 20% |
| Line and approval costs: ratios from **one** cancer drug (Tucker et al. 2019) | Cost of a quality upgrade |

**Main weakness:** line and approval costs come from a single drug and are applied to all. This is a working paper and has not been peer reviewed. It shows which measure deserves study, not what an agency should buy, and it is not medical advice.

## How it works

1. **`build_data.py`** reads public US labels, shortages and recalls, and finds the company that actually makes each drug.
2. **`shortage_model.py`** samples failures of ingredient suppliers, plants and lines, then splits one budget between stock, shared backup lines and quality upgrades with a mixed-integer program.
3. **A simulator** scores each plan month by month on 200 unseen histories of 20 years. Backup lines can fail too, and penicillin and cancer drugs never share a line with the others.

One test checks the simulator against a published result: a single maker without protection misses about 10% of demand.

## Run it

```bash
pip install -r requirements.txt pytest
python -m pytest -q          # tests, under a minute
python data_analysis.py      # numbers about the FDA tables
python experiments.py        # all plans, about 70 minutes on 2 cores; skips runs already in results/
python summary.py            # tables with intervals
python figures.py            # figures
```

To try your own numbers, change `Params` in `shortage_model.py`: line cost, approval cost, start-up time, stock cost.

## Files

| Path | Content |
|---|---|
| `shortage_model.py` | Failures, optimisation model, simulator |
| `experiments.py`, `summary.py`, `figures.py` | Every run, number and figure in the paper |
| `build_data.py`, `data_analysis.py` | Download, cleaning and statistics |
| `data/` | The three tables and their [source](data/SOURCE.md) |
| `results/` | Output of all 150 runs |
| `paper/` | LaTeX source and PDF |
| `tests/` | Model checks, and checks that the paper matches the results |

## Next steps

- Real quotes for a flexible sterile line and for adding one drug to it.
- Real prices, volumes and plant sites, and weights for how critical each drug is.
- Time lost when the line switches between drugs.

## Author

Muatasem Hadi, master's student in Industrial Engineering, Telkom University. Prepared with an AI assistant (Claude).
