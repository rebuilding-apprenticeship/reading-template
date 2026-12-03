# RDG-10 checks

Run with `python run.py check RDG-10`. These checks look only at the shape of `MEMO.md`.

| Check | What it verifies |
|---|---|
| `test_memo_has_every_section_in_order` | the four headings from the template (Decision and recommendation, The risks, How confident I am, Next step), each with your own words, and the decision first |
| `test_memo_length` | 150 to 400 words, not counting headings, comments and the To, From and Date lines |
| `test_memo_has_no_code` | no code blocks (fenced or indented), no `inline code`, no file names, no function calls, no names from the code (`snake_case`, `camelCase`) |
| `test_risks_and_next_step` | at least two risks (list items or paragraphs), and an estimate of time in the next step |

`python run.py submit` also writes `RDG-10/MEMO-REPORT.md` for your reviewer (`report.py`): the word count, a readability estimate, your first two sentences, and any words from `jargon.txt` that a non-engineer may not know. None of it is scored, and none of it fails a check. A word on the list is fine if you define it in the same sentence.

**Cannot judge:** anything that matters. Whether the recommendation is clear and right, whether the two risks are the ones that matter most to this reader, whether they are stated in customers and money and are accurate to the code, whether your confidence is honest, and whether a product manager could act on the memo. Your reviewer reads it, and where possible asks a non-engineer to read it and say what you recommend, what the biggest risk is and what happens next.
