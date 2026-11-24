# RDG-01 checks

Run with `python run.py check RDG-01`. These checks look at the *shape* of your work, not its quality.

| Check | What it verifies |
|---|---|
| `test_variant_chosen` | you started the exercise with a variant (`RDG-01/VARIANT` says `py` or `ts`) |
| `test_reading_has_every_section` | each `READING-<fn>.md` has the headings from the template (One sentence, Contract, Orient, State, Failure points, Predictions, One surprise, I don't understand yet), each with something of yours under it |
| `test_predictions_made_and_run` | at least three cases of your own per function, each with a prediction and an actual result, and each case appears in the harness log `RDG-01/runs/<fn>.txt` |
| `test_predictions_committed_before_running` | the harness run that produced your actual results happened at a commit where the predictions were already written and committed |

Headings are matched loosely: case, punctuation and numbering don't matter.

`python run.py submit` also writes `RDG-01/PREDICTIONS-REPORT.md`, a predicted-vs-actual table for your reviewer.

**Cannot judge:** whether your one sentence and contract are accurate, whether your three inputs really sit at the edges, whether you marked your predictions right or wrong honestly, whether your surprise is a real one, and whether you found anything the docstrings don't say. That is most of the exercise, and it's your reviewer's job.
