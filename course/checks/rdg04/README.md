# RDG-04 checks

Run with `python run.py check RDG-04`. These checks look at the shape of `READING.md` and compare your call chain with a curator's reference path.

| Check | What it verifies |
|---|---|
| `test_reading_has_every_section` | every heading from `READING-template.md`, with your own words under each |
| `test_endpoint_named` | the Endpoint section names exactly one of the three endpoints in the brief |
| `test_call_chain_has_enough_hops` | the Data flow section has at least 10 numbered hops, each with a `file:line` |
| `test_references_exist` | every `file:line` in the file exists in `RDG-04/<variant>/` (paths from the variant's folder; a range like `file.py:10-14` is fine) |
| `test_chain_follows_the_reference_path` | at least 60% of your hops point into a function on the reference path for your endpoint, and together they reach at least 40% of its hops |
| `test_sql_is_named` | the Data flow section names at least three SQL statements |
| `test_sequence_diagram` | a code block under Sequence diagram with at least six arrows |
| `test_most_likely_bug_points_at_code` | "Most likely bug" has a `file:line` that exists, and at least 30 words |
| `test_tables_filled` | at least three complete rows in each of the State, Failure points and What I'd test tables |

**How the path comparison works.** The curator's reference path is a list of hops, each one or more functions (or single lines, such as where the middleware order is set). `paths.json` stores a salted hash of every line of every function on it, so the checks can tell whether your `file:line` is on the path without the path being readable here. Any line inside the function counts, so you don't have to guess the exact line. Different valid routes through the code (for example, citing the decorator instead of the wrapper it creates) land in the same function. `python run.py submit` writes `RDG-04/TRACE-REPORT.md` with the hop-by-hop result and the coverage percentage for your reviewer.

**Cannot judge:** whether each hop says the right thing about the data at that point, the state table and failure analysis, whether your diagram is right, whether you saw what the configuration changes, and whether your most likely bug is a good bet. Your reviewer covers these in the explain-back. If you're sure a hop is real and the checks say it isn't on the path, say so in your pull request.
