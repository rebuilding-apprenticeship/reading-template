# RDG-12 checks

Run with `python run.py check RDG-12`. RDG-12 is a live gate: there is no automated scoring. These checks only confirm your notes exist and will be useful to you in the session.

| Check | What it verifies |
|---|---|
| `test_notes_have_your_words` | `NOTES.md` has your own words under at least four headings (besides "I don't understand yet") |
| `test_dont_understand_list_is_not_empty` | the "I don't understand yet" list has at least one real item |
| `test_code_references_exist` | only once `RDG-12/codebase/` exists (it appears in your sandbox at the start of the session): every `file:line` in your notes is in it. Skipped before then |

**Cannot judge:** everything the gate is about: whether your summary is accurate, whether you can follow a request and answer pointed questions about the code, whether you predict behaviour under crash and concurrency, and whether you explain clearly and say "I don't know" when it's true. Two seniors rate the live session against the curriculum's rubric and listening guide.
