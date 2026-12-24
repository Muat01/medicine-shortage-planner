# Protecting many injectable drugs made in the same plants: what is known and what is missing

I found no published drug-shortage model that plans protection for a portfolio of drugs sharing plants, choosing stock, shared backup capacity and quality upgrades together under one budget. Each part exists separately, and the closest general theory comes from the automobile industry. This is a statement about what the searches turned up, not proof that no such model exists.

## The problem

### Causes of injectable shortages

Manufacturing quality is the leading explanation, and the market does not pay for it. Buyers cannot observe the quality of a generic injectable, so price competition rewards cutting quality spending ([Woodcock 2012](https://doi.org/10.1038/clpt.2012.220) (not read in full)). A system dynamics study of the US market found that rewarding quality could help in the long run, while faster approvals had limited lasting effect ([Naumov 2024](https://doi.org/10.1002/joom.1334) (not read in full)).

### Shortages concentrated in plants

Shortages cluster by plant, which single-drug models cannot show. A study of the United States linked 4,741 shortages in 2015-2020 to 136 finished-product plants ([Lee 2026](https://doi.org/10.1287/mnsc.2024.08337) (not read in full)); its authors' university reports an average of 33 per plant ([Notre Dame](https://mendoza.nd.edu/news/learning-from-a-crisis/)). One event can also hit many drugs: when a tornado struck a plant in Rocky Mount, 21 products in the portfolio of the non-profit supplier Civica overlapped with that plant's output ([Civica testimony](https://www.finance.senate.gov/imo/media/doc/1205_coukell_testimony.pdf)).

Public recall records temper this picture. Among 441 quality recalls of injectables by firms with approved products since 2015, about 10% covered more than one drug. The share was about 21% when the cause was process-wide, such as lack of sterility assurance, and 5% when it was specific to a product; counting one firm's recalls within 30 days together raises these to 26% and 16%. Drug names were matched by text rules, and a recall is not the same as a plant shutdown. Multi-drug failure is therefore real but not the usual quality event, and its frequency must be measured rather than assumed.

## Existing models

### Single-drug design

The main models protect one drug at a time. A stochastic programme for two cancer drugs found that a profit-maximising firm holds no stock and accepts about 6% and 11% expected shortage; requiring several suppliers plus a 10% price rise was the cheapest way to bring the second drug to 5% ([Tucker 2019](https://doi.org/10.1080/24725854.2019.1646441)). A closed-form follow-up put a lean chain at 10%, falling to 5% with half the failure rate and to 4% with a backup supplier ([Tucker 2022](https://doi.org/10.1016/j.cie.2022.108258)). Both treat failures as independent. The second also leaves out stock and names the cost-effectiveness of quality upgrades as open work.

Quality has since become a decision, but still for one drug. A 2026 preprint lets the firm choose a plant's quality level at a cost, and the cheapest level always won in its case study ([Sabogal 2026](https://arxiv.org/abs/2606.00896)). It holds no finished stock and has no repair dynamics.

### Stock and backup capacity

Stock and backup capacity partly replace each other. For one pharmaceutical firm, reserve stock and fast-response capacity were substitutes only while no second source existed ([Lücker 2017](https://doi.org/10.1016/j.omega.2017.01.001) (not read in full)). For whole countries the evidence concerns uniform rules: six months of stock would prevent about 70% of German shortages, which lasted 90 days at the median and 195 on average ([Gandjour 2026](https://doi.org/10.1038/s41598-026-53010-8)). That study asks how long the stock should last, not which drugs should get it.

### Several products together

Models with several products exist outside this question. One combines flexible plants with finished stock against the worst plant failure and shows that the best allocation of stock reverses as flexibility grows, using an automobile case ([Simchi-Levi 2018](https://doi.org/10.1111/poms.12887) (not read in full)). Another asks which suppliers deserve flexible backup and finds that long, rare failures deserve it most ([Saghafian 2016](https://doi.org/10.1287/opre.2016.1478) (not read in full)). In pharmaceuticals, multi-product work targets scheduling across freeze-drying sites ([Sampat 2020](https://doi.org/10.1002/aic.17069) (not read in full)) or network design under uncertain demand rather than plant failure ([Blossey 2026](https://doi.org/10.1016/j.ijpe.2025.109902) (not read in full)).

| Study | Several drugs | Shared plants | Stock | Shared backup | Quality as a priced choice | Plant failures |
|---|---|---|---|---|---|---|
| Tucker 2019 | no | no | yes | no | no | yes |
| Tucker 2022 | no | no | no | no | scenario only | yes |
| Sabogal 2026 | no | no | raw material only | no | yes | yes |
| Gandjour 2026 | all, one rule | no | yes | no | no | observed shortages |
| Simchi-Levi 2018 (abstract) | cars | yes | yes | flexible plants | not stated | worst case |
| Blossey 2026 (abstract) | not stated | not stated | not stated | flexibility | not stated | demand only |
| **This project** | yes | yes | yes | yes | yes | yes |

Among 192 papers found that cite the two Tucker models (at most 100 taken for each), judged by title, none describes this combination.

## Research question

With a fixed budget, how should a group of essential injectables made in shared plants be protected by drug-specific stock, shared backup capacity and quality upgrades, and how much is lost by planning each drug alone?

One point of theory shapes the design. If each drug has only its own stock, the expected total shortage is a sum over drugs, so shared failures do not change it. They matter when drugs compete for the same backup line, when one quality upgrade protects many drugs at once, or when the aim is to avoid the worst months. A model without these features would find nothing new by construction. It is also possible that planning drug by drug turns out nearly as good, and that would be a useful result to report.

## Data and its limits

Public FDA records give shortages, recalls and recall events. Plant repair times and failure rates can start from Tucker's published values, and shortage lengths can be compared with the German figures. Label text names the actual maker for about 60% of generic injectable labels, which gives real drug portfolios by company. Three things are still not public in usable form as far as these searches show: which plant of a company makes each drug, plant costs, and the cost of a quality upgrade. In the current shortage records, 1,139 of 1,608 carry no reason. How drugs are split among a maker's plants will therefore be assumed and labelled so, with wide sensitivity ranges.

Coverage: The papers I read came to me mostly as an automatic summary of their text, so check exact numbers against the paper before reuse; for Tucker 2019 that was the matching thesis chapter, not the article. The Elicit index could not be searched, and the free copy of Simchi-Levi 2018 would not open.
