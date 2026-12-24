# Data source

All tables are built from [openFDA](https://open.fda.gov/), a public service of the US Food and Drug Administration, downloaded on 24 December 2026. openFDA content is public domain under CC0 1.0 unless noted ([terms](https://open.fda.gov/license/)). FDA does not endorse this project, and it says that openFDA data should not be used to make decisions about medical care.

| File | From | Content |
|---|---|---|
| `drug_maker.csv` | drug labels | One row per generic injectable label: drug, seller, maker, and whether the maker is named on the label, assumed from the seller, or unknown |
| `current_shortage_records.csv` | drug shortages | Current injection records that state availability |
| `recall_events.csv` | recall enforcement reports, NDC directory | Quality recalls of injectables by firms with approved products, published since 2015 |

`python build_data.py some_folder` rebuilds them. Counts will differ a little because openFDA changes daily. On two labels (liraglutide and teriparatide) a sentence about chemical synthesis was misread as a maker and the maker was set to unknown by hand; the current script takes the seller, Teva, instead.

Drug and company names are cleaned by text rules, so single rows can be wrong. A company's number of drugs says nothing about its quality, and the model does not predict that any named company will fail.
