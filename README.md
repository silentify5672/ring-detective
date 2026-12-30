# Ring Detective

Finds groups of bank accounts that may be laundering money together, then uses an AI investigator to lay out the evidence for and against each case. A person decides.

**[Try it online](https://ring-detective.streamlit.app)**. It may take a minute to wake up if nobody has used it for a while.

![The start page](docs/start.png)

![A case in Ring Detective](docs/case.png)

![The AI arguing both sides, with its facts checked](docs/ai-report.png)

**The problem:** criminals split stolen money across many accounts, so each payment looks normal. The pattern only shows when you look at the accounts together. This is for the people at banks who go through those alerts.

## Results

Trained on 1-6 September and tested on 7-10 September (1,990 laundering transfers).

| Method | Real rings in top 100 | Transfers checked | Laundering caught |
|---|---|---|---|
| Biggest transfers | - | 850 | 4 (0.2%) |
| Biggest ACH transfers | - | 850 | 24 (1.2%) |
| Our model, without making rings | - | 850 | 635 (31.9%) |
| **Ring Detective** | **90** | **850** | **714 (35.9%)** |

A ring counts as real if at least 2 of its transfers, and at least 25% of them, are labelled laundering. With only 100 rings, luck alone could move the 90 to anywhere from about 83 to 94.

**Do the rings help?** Yes. The same model, picking the same number of payments one by one, catches 79 fewer laundering payments.

### A second dataset, tested once

IBM's LI-Small data has about half as much laundering: 1 payment in 1,698, against 1 in 899 above. We retrained on its first six days and ran the finished code on the next four once, with no changes.

| Method | Real rings in top 100 | Transfers checked | Laundering caught |
|---|---|---|---|
| Biggest transfers | - | 396 | 4 (0.3%) |
| Biggest ACH transfers | - | 396 | 9 (0.6%) |
| Our model, without making rings | - | 396 | 164 (11.4%) |
| **Ring Detective** | **44** | **396** | **233 (16.2%)** |

The score is lower, so 90 out of 100 shouldn't be expected everywhere. The ranking still works: 22 of the top 25 rings were real, and rings again beat checking payments one by one. Every flagged payment was ACH here too.

### More on the first dataset

**Running live:** `replay.py` checks every 12 hours, using only the payments made so far. It flagged 85 of the 90 real rings, 56 of them before all their payments were made. On average, 38% of a ring's payments were still to come. Across all the checks it flagged 1,364 payments, and 837 of them were laundering.

**The AI investigator:** on 50 cases (half real, half not), Gemini 3.5 Flash-Lite judged 30 correctly. It missed 14 of the 25 real ones, raised 4 false alarms and was unsure twice. Taking the top half of our own ranking gets 42 right, though that method is told half are real and the AI isn't. So the AI explains cases and a person decides. 101 of its 104 factual claims matched the payments. The other 3 were real mistakes, and the app hides claims like that.

**What it misses:** every payment in the top 100 rings is an ACH transfer. ACH is 12% of payments in the learning days but 83% of the laundering, so the model leans on it heavily. None of the 268 laundering payments made by cheque, card, cash or Bitcoin were caught. Also, about 38% of laundering transfers don't belong to any labelled pattern. We catch very few of those.

## Try it in two minutes

You need Python 3.13. The `demo/` folder has saved results, so there's no big download and no API key.

**Windows**
```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m streamlit run app.py
```

**Mac or Linux:** use `.venv/bin/python` wherever you see `.venv\Scripts\python`.

The start page explains the idea to someone who has never heard of it. 99 of the 100 demo cases have an AI report, and the buttons at the top open three good ones. In case 49 the fact check caught the AI adding up wrongly: it said 42,148.64 euros, but the payments come to 56,148.64.

To run the whole search on a small fake dataset:
```
.venv\Scripts\python make_sample.py
.venv\Scripts\python search.py data/sample.csv output/sample
```

## Get our results yourself

Get the file by following [data/README.md](data/README.md), then:

```
.venv\Scripts\python explore.py
.venv\Scripts\python search.py
.venv\Scripts\python replay.py
```

`search.py` prints the table above. It takes a few minutes and needs several GB of memory. The app then shows your own results instead of the demo.

## How we tested it

- **Learning and testing are kept apart by time.** The model learns from 1-6 September and is scored on 7-10 September. Settings were tuned inside the first six days.
- **The last days are left out.** From 11 September the data has only 715 payments between different accounts, and most are laundering, which would make any score look better than it is.
- **Fair comparison:** the simple methods get to check the same number of payments (850).
- **The AI never sees the labels.** Its 50 test cases were run once, after the prompt was final. An earlier version of the prompt had been tried on 4 of them.
- **A weakness:** we looked at the test days three times while improving the search, so the first set of scores may be a little high. That's why we ran the second dataset only once.

## Turn on the AI investigator

Copy `.env.example` to `.env` and add a free Gemini API key from [Google AI Studio](https://aistudio.google.com/api-keys). Then:

```
.venv\Scripts\python ai_test.py --practice
```

This needs `search.py` to have been run first. AI answers vary, so your numbers may differ slightly. Use the library versions in `requirements.txt` to match our search results exactly: newer ones gave 92 real rings instead of 90. Google may use what you send on the free tier, so never use real bank data with it.

## How it works

| File | Job |
|---|---|
| `detective/data.py` | Loads transfers and splits them into earlier and later days |
| `detective/rings.py` | Scores every transfer, then links the suspicious ones into rings |
| `detective/why.py` | Works out which clues made the model flag a ring |
| `detective/score.py` | Measures the results against simple baselines |
| `detective/investigator.py` | The AI on Gemini: looks things up and argues both sides |
| `detective/factcheck.py` | Checks the AI's numbers and sources against the data |
| `detective/explain.py` | Turns a ring into plain English and draws the picture |
| `detective/pictures.py` | Small drawings for the start page |
| `search.py` | Runs the search and saves the top cases |
| `replay.py` | Replays the test days live, to see how early rings are caught |
| `detective/privacy.py` | Swaps account numbers for made-up ones before anything goes to the AI |
| `ai_test.py` | Compares decisions with and without the AI |
| `write_reports.py` | Asks the AI to write up the top cases that have no report yet |
| `app.py` | The investigator's screen |

Run the tests with `.venv\Scripts\python -m pytest`.

Results and failed ideas are in [EXPERIMENTS.md](EXPERIMENTS.md).

## What a bank would still need

- **Its own training data.** This model learned from a simulator and would need retraining on past cases.
- **A live payment feed.** We replay a file. A bank would run the same check on a schedule.
- **Logins and permanent records.** Decisions here last only while the page is open, and can be downloaded.
- **Stronger privacy.** Account numbers are hidden from the AI, but it still sees times and amounts.
- **Legal and fairness review.** A wrong flag can hurt someone, so a person always decides.

## Limits

The data is synthetic, so results here don't show how this would perform at a real bank. It is a student project, not a compliance tool. The fact check covers the AI's numbers and sources, not its opinions.

## Credits

Data: IBM, [AML-Data](https://github.com/IBM/AML-Data), [CDLA-Sharing-1.0](https://cdla.dev/sharing-1-0/). The `demo/` folder holds a changed part of it under the same licence.

AI model: Google Gemini 3.5 Flash-Lite. Libraries: pandas, NumPy, SciPy, scikit-learn, Streamlit, the OpenAI Python client and python-dotenv.

By Maneesh Gownda Ramesh. The code and text were written with a lot of help from Claude, an AI assistant. The code is under the [MIT licence](LICENSE).
