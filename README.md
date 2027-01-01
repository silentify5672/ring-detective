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
| Biggest transfers | - | 900 | 4 (0.2%) |
| Biggest ACH transfers | - | 900 | 26 (1.3%) |
| Our model, without making rings | - | 900 | 834 (41.9%) |
| **Ring Detective** | **99** | **900** | **802 (40.3%)** |

A ring counts as real if at least 2 of its transfers, and at least 25% of them, are labelled laundering. With only 100 rings, luck alone could move the 99 to anywhere from about 95 to 100.

**Do the rings help?** Not by catching more, at least not every time. Picking the same number of payments one by one catches slightly more here (834 against 802) and less on the second dataset (254 against 284). What rings add is a whole case for a person to look at, instead of 900 loose payments.

### A second dataset

IBM's LI-Small data has about half as much laundering: 1 payment in 1,698, against 1 in 899 above. We retrained on its first six days and tested on the next four.

| Method | Real rings in top 100 | Transfers checked | Laundering caught |
|---|---|---|---|
| Biggest transfers | - | 430 | 4 (0.3%) |
| Biggest ACH transfers | - | 430 | 10 (0.7%) |
| Our model, without making rings | - | 430 | 254 (17.7%) |
| **Ring Detective** | **53** | **430** | **284 (19.8%)** |

The score is lower, so 99 out of 100 shouldn't be expected everywhere. The ranking still works: all of the top 25 rings were real.

### Data from a different maker

SAML-D comes from Bournemouth University, not IBM: 9.5 million made-up payments over 10 months. We retrained on the first 60% of days and tested on the rest once, with no changes to the search (`other_maker.py`). That part has 4,079 laundering payments.

| Method | Real rings in top 100 | Transfers checked | Laundering caught |
|---|---|---|---|
| Biggest transfers | - | 518 | 31 (0.8%) |
| Our model, without making rings | - | 518 | 518 (12.7%) |
| **Ring Detective** | **97** | **518** | **494 (12.1%)** |

- **It isn't limited to ACH.** Laundering is spread over all seven payment types here, and the rings caught some of each. It did best on cash withdrawals (201 of 550) and worst on ACH (21 of 459).
- **The data makes this easier than real life.** 77% of the laundering is between two accounts that never pay each other again, against 1% of normal payments. Real customers make one-off payments all the time.
- **The share caught looks low because the test is longer.** 100 rings have to cover 128 days here, not 4.

### More on the first dataset

**Running live:** `replay.py` checks every 12 hours, using only the payments made so far. It flagged 98 of the 99 real rings, 76 of them before all their payments were made. On average, 45% of a ring's payments were still to come. Across all the checks it flagged 1,116 payments, and 953 of them were laundering.

**The AI investigator:** on 50 cases from an earlier version of the search (half real, half not), Gemini 3.5 Flash-Lite judged 30 correctly. It missed 14 of the 25 real ones, raised 4 false alarms and was unsure twice. Taking the top half of our own ranking gets 42 right, though that method is told half are real and the AI isn't. So the AI explains cases and a person decides. 101 of its 104 factual claims matched the payments. The other 3 were real mistakes, and the app hides claims like that.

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

The start page explains the idea to someone who has never heard of it. All 100 demo cases have an AI report, and the start page opens four good ones. In case 40 the fact check caught the AI adding up wrongly: it said 75,439.42 euros, but the payments come to 94,436.10.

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
- **Fair comparison:** the simple methods get to check the same number of payments (900).
- **The AI never sees the labels.** Its 50 test cases were run once, after the prompt was final. An earlier version of the prompt had been tried on 4 of them.
- **A weakness:** we've looked at the first dataset's test days four times and the second's twice, so the scores may be a little high. Changes were always chosen on earlier practice days.

## Turn on the AI investigator

Copy `.env.example` to `.env` and add a free Gemini API key from [Google AI Studio](https://aistudio.google.com/api-keys). Then:

```
.venv\Scripts\python ai_test.py --practice
```

This needs `search.py` to have been run first. AI answers vary, so your numbers may differ slightly. Use the library versions in `requirements.txt` to match our search results exactly, because newer ones can give slightly different numbers. Google may use what you send on the free tier, so never use real bank data with it.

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
| `other_maker.py` | Tests the same search on SAML-D, from a different maker |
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
