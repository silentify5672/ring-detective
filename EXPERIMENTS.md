# Experiment log

One row for each thing tried, including the ones that didn't work.

## Tuning: learn from 1-3 September, check on 4-6 September

The test days were not used to choose between these. "Real" means at least 2 laundering transfers and at least 25% of the group.

| # | Date | Idea | Real in top 100 | Transfers checked | Laundering caught |
|---|---|---|---|---|---|
| 1 | 30 Dec | Fans of 5+ partners | 43 | 1,104 | 318 (22.6%) |
| 2 | 30 Dec | Fans of 4+ | 39 | 890 | 237 (16.9%) |
| 3 | 30 Dec | Fans of 3+ | 40 | 1,097 | 256 (18.2%) |
| 4 | 30 Dec | Fans of 6+, split by payment type | 47 | 1,194 | 359 (25.6%) |
| 5 | 30 Dec | Fans of 5+, split by payment type | 50 | 832 | 365 (26.0%) |
| 6 | 30 Dec | Fans of 4+, split by payment type | 46 | 797 | 331 (23.6%) |
| 7 | 30 Dec | **Fans of 3+, split by payment type (chosen)** | **57** | **650** | **364 (25.9%)** |

## A new approach: score every transfer, then link them into rings

HI-Small_Patterns.txt shows eight laundering shapes. Our fans and loops only covered three, and half the loops last longer than our 3-day limit. So instead of looking for shapes, a model scores each transfer and the suspicious ones are joined up. Same practice days as above.

| # | Date | Only link transfers scoring above | Real in top 100 | Transfers checked | Laundering caught |
|---|---|---|---|---|---|
| 8 | 30 Dec | 0.10 | 65 | 449 | 415 (29.5%) |
| 9 | 30 Dec | 0.05 | 74 | 581 | 482 (34.3%) |
| 10 | 30 Dec | **0.03 (chosen)** | **77** | **663** | **519 (36.9%)** |
| 11 | 30 Dec | 0.02 | 78 | 711 | 538 (38.3%) |

## Test: learn from 1-6 September, check on 7-10 September

| Version | Real in top 100 | Transfers checked | Laundering caught |
|---|---|---|---|
| 1. Fans of 5+ and loops | 51 | 1,187 | 361 (18.1%) |
| 2. Fans of 3+, split by payment type | 66 | 706 | 417 (21.0%) |
| 3. Score transfers, then link rings | 90 | 850 | 714 (35.9%) |

We have now looked at the test days three times. Settings were always chosen on the practice days, but the more often we look, the less the test proves. Before submitting, confirm on a dataset we've never opened, such as LI-Small.

## Live replay: check every 12 hours from 7 to 10 September

Each check sees only the last 3 days of payments, and people look at the top 100 rings.

| Real rings flagged | Flagged before all payments were made | Average share of payments still to come | Payments flagged | Laundering among them |
|---|---|---|---|---|
| 85 of 90 | 56 | 38.2% | 1,364 | 837 |

## What we learned

- **Don't look for fixed shapes.** Scoring transfers first finds rings of any shape.
- **Payment type matters.** Nearly all the patterned laundering is ACH.
- **The last 8 days are a trap.** From 11 September, normal traffic stops and nearly 60% of what's left is laundering. We drop those days.
- **Some laundering is almost invisible.** On the practice days, 562 of 1,405 laundering transfers had no labelled pattern, and the top 1,000 scores held only 15 of them.

## Try next

- Run the AI investigator, and compare it with the model alone
- Confirm the result on LI-Small

## AI investigator, first real run (30 December)

Gemini 3.8 Flash kept timing out on the free tier, so we moved to Gemini 3.5 Flash-Lite. On 4 test cases it said "unsure" every time (1 was laundering, 3 weren't). The fact check hid 1 of its 5 claims, which named an account that wasn't in the payment it cited.

It was treating missing invoices as a reason not to decide, and nothing told it how the accounts normally behave. Version 2 fixes both and asks for a likelihood. We're trying it on 12 cases outside the 50-case test. Those 4 reports get redone with the final prompt.

## AI investigator, 11 practice cases (30 December)

Version 2 decides more often, but not well. It got 4 right, missed 4 of the 5 real cases, raised 2 false alarms and was unsure once. Its likelihoods ranked real cases above false ones 43% of the time, where guessing gets 50%. Eleven cases is a small sample.

What we decided: the AI explains cases and doesn't judge them. The site no longer shows its verdict. We stopped changing the prompt here, because more tweaking on 11 cases would only fit those 11. The 50-case test gets run once with this prompt, and we report whatever it says.

The fact check stopped 5 of 21 claims. At least two were blocked unfairly: the AI wrote "39-hour" for 39.8 hours and "10-hour" for 10.9. Rounding down is now allowed.

## AI investigator, the 50-case test (30 December)

Run once, with the version 2 prompt and Gemini 3.5 Flash-Lite. 25 cases were real and 25 weren't.

| | Right | Missed | False alarms | Unsure |
|---|---|---|---|---|
| AI investigator | 30 | 14 | 4 | 2 |
| Our ranking, top half | 42 | 4 | 4 | 0 |

The comparison favours our ranking, which is told that half the cases are real. Leaving that aside, the AI's likelihood put a real case above a false one 66% of the time (95% range 50% to 80%, where 50% is guessing). It did better than on the 11 practice cases, but it still misses more than half of the real ones.

96 of its 104 claims passed the fact check. The AI stays an explainer, not a judge.

## Fixing the fact check (30 December)

We read all 8 claims it blocked in the 50-case test. Three were real AI mistakes: two wrong totals and one account that doesn't exist. The other 5 were true. The check couldn't read dates like "September 8" or numbers like "18 million". It now reads both, and also rejects dates outside the payments a claim points to. After the fix, 101 of 104 claims pass. The AI's answers and verdicts didn't change.

## Same code, newer libraries (30 December)

A clean install with the library versions in `requirements.txt` gave exactly the same cases and scores as before. With newer NumPy, pandas and scikit-learn, the search found 92 real rings in the top 100 instead of 90, and caught 716 laundering payments instead of 714. We keep reporting the original run.

## Do the rings help? (30 December)

We gave our model's highest-scoring payments a fair fight against the rings, with 850 payments each. Payments alone caught 635 laundering payments and the rings caught 714. A simpler model that only sees each payment, and nothing about its accounts, caught 154. So most of the gain comes from describing the accounts, and the rings add some more.

## Why rings get flagged (30 December)

For each ring, we swapped groups of clues for those of ordinary payments and measured how far its score fell. The payment type was the strongest clue in nearly every case, and all 850 payments in the top 100 rings are ACH transfers. That is a quirk of this data: 83% of the laundering in the learning days uses ACH. A bank whose criminals use something else would get poor results until the model is retrained. The site now shows these reasons and the weak spot.

## The second dataset, LI-Small (30 December)

Run once with the finished code, retrained on that dataset's first six days. It has 6,119,424 payments and 3,428 labelled as laundering. In the four test days, 1 payment in 1,698 is laundering, about half the rate of HI-Small.

- 44 of the top 100 rings were real (likely range 35 to 54), against 90 on HI-Small.
- 10 of the top 10 and 22 of the top 25 were real, so the best cases still come first.
- The rings caught 233 laundering payments, the same model without rings caught 164, and the biggest payments caught 4. Each got to check 396.
- The search only found 52 real rings in total, and 44 of them were in the top 100. The limit here is finding rings, not ranking them.

We changed nothing afterwards.

## Reports for the top 100 (30 December)

99 of the top 100 cases now have an AI report. Reading the 14 claims the fact check hid, 6 were true: it couldn't read clock times like "16:53", or totals for just one currency. It now can, and rejects times that don't match. 190 of 198 claims in the demo pass, and the 50-case result stays at 101 of 104. Most of what's still hidden is wrong totals and counts.
