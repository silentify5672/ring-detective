# Demo data

Saved results, so you can open the app without downloading the full dataset.

- `cases.json`: the 100 rings our search ranked highest
- `transfers.csv`: all payments in the test days that involve those accounts
- `reports/`: AI reports for some of the cases, written by Gemini 3.5 Flash-Lite
- `replay.json` and `results.json`: scores from `replay.py` and `search.py`

**Where it comes from:** IBM's synthetic [AML-Data](https://github.com/IBM/AML-Data) (HI-Small). No real people or accounts are in it.

**What we changed:** we kept only some payments and columns, added row numbers, and removed the laundering labels.

**Licence:** the data in this folder is shared under the [Community Data License Agreement, Sharing, Version 1.0](https://cdla.dev/sharing-1-0/), the same licence as the original. The project's MIT licence covers the code only.
