# Using the Clear-BIAS application

A guide to the three screens and to every term they show.

Start it with:

```bash
streamlit run src/clear_bias/app/main.py
```

The application reads the database. The only action that writes anything, or
costs anything, is the run button on the first screen.

---

## The short version

```
Screen 1   pick a trial result, and run the assessment on it
Screen 2   see everything that happened during one run
Screen 3   compare the system, the 2025 ChatGPT run, and the Cochrane reviewers
```

---

## Words that appear everywhere

**Case.** One review, one trial, one outcome. A trial assessed for two different
outcomes is two cases, because RoB 2 judges a result, not a study.

**Run.** One execution of the method on one case. A case can have several runs,
for example with different models. Case numbers and run numbers are therefore
different, and do not line up.

**Domain.** One of the five RoB 2 areas: randomisation, deviations from the
intended interventions, missing outcome data, measurement of the outcome, and
selection of the reported result. Each gets its own judgment, plus an overall
one.

**Judgment.** One of `low`, `some concerns`, or `high`.

**Human Cochrane.** What the Cochrane reviewers published. The reference.

**Taneri ChatGPT.** What ChatGPT produced in the Taneri 2025 study, taken from
the published workbook. Only the labels were published, never the reasoning.

**Clear-BIAS.** What this system produced, running the same nine prompts today.

---

## Screen 1 — Data and case selection

Every imported case, and a button to run one.

| Column | Meaning |
| --- | --- |
| Review | the Cochrane review the case belongs to |
| Study | the trial, as the review labels it |
| Outcome | the exact result being judged |
| PDF | whether the trial report is registered and on disk |
| Human gold | whether the Cochrane judgment is available for comparison |
| Status | `ready` when a PDF is registered, `incomplete` when it is not |
| Run done | whether the case already has a completed run |

The table is a view. The action is the selector below it.

A run sends nine requests to the model and costs roughly $0.25. If the case has
already been run, the button is hidden until you confirm, because a second run
creates a second record rather than replacing the first.

---

## Screen 2 — Run and trace

Everything that happened during one run.

**Configuration.** The exact settings that produced this run: the provider, the
model, its parameters, how the PDF was sent, and the routing. This is what makes
a run reproducible.

**The nine steps.** One row per request. Prompt 1 introduces the article,
prompt 2 sets the role and the outcome, prompts 3 to 7 take one domain each,
prompt 8 asks for the overall judgment and the direction of bias, and prompt 9
asks the model to re-evaluate and produce a final table.

Selecting a step shows the exact text sent and the exact text returned. Both are
stored verbatim. The response is the model's own writing, not evidence extracted
from the PDF.

**Final AIResult.** The six judgments the system settled on for this case, plus:

| Field | Meaning |
| --- | --- |
| `direction_of_bias` | which way the model expects the bias to point |
| `selected_effect_of_interest` | which Domain 2 branch the model used, `assignment`, `adhering`, or `unknown` |
| `parse_status` | whether all six judgments could be read: `success`, `partial`, or `failed` |
| `interpretation_version` | which version of the reading rules produced this result |
| `parser_notes` | which prompt each judgment came from |

`parser_notes` is the audit trail. It reads like this:

```
d1: confirmed at prompt 9
d3: from prompt 5, not restated
```

The first means the model repeated that judgment in its final table. The second
means the final table did not mention Domain 3, so the judgment was taken from
the step where the model actually made it.

This matters because prompt 9 does not always restate everything. Across the
first fourteen runs it repeated a judgment 79 times, omitted one 26 times, and
never changed one.

---

## Screen 3 — Results and comparison

**The headline.** How often each AI source agreed with the Cochrane reviewers.

The two numbers rest on different samples. Taneri ran 84 cases in 2025. This
system has run a smaller number so far, and its figure is a pilot result, not a
performance claim.

**The comparison table.** One row per case and domain, with the three sources
side by side. A marked cell is a domain where Clear-BIAS and the Cochrane
reviewers disagree.

**Trace details.** Pick a case and a domain to see why the system said what it
said. Two panels:

*Where the final judgment came from.* The step the value was read from. This
varies by case, and is taken from the run's own record, not assumed.

*Where the model reasoned about this domain.* Always that domain's own prompt,
because the Taneri sequence gives each domain one prompt: 3 for D1, 4 for D2,
5 for D3, 6 for D4, 7 for D5. This is where the model works through the
signalling questions and explains itself.

The two are usually different steps. The first is a summary line. The second is
the reasoning.

**The metric tables.** For each domain and for the overall judgment:

| Metric | Meaning |
| --- | --- |
| quadratic weighted kappa | agreement beyond chance, counting a two-step error as worse than a one-step error |
| accuracy | the share of exact matches |
| confusion matrix | rows are the Cochrane judgment, columns are the AI judgment |
| sensitivity, specificity, PPV, NPV | per judgment class, one against the rest |

`N/A` means the metric is undefined for this data, usually because a class never
appears. It is never shown as zero.
