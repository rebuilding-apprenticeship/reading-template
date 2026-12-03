# RDG-06 checks

Run with `python run.py check RDG-06`. These checks look at the shape of `READING.md` and run your tests against two builds.

| Check | What it verifies |
|---|---|
| `test_reading_has_every_part` | `READING.md` has Orient, Data flow, State, Failure points, What I'd test, Issues, First production failure and I don't understand yet, each with your own words |
| `test_issues_table_is_complete` | the Issues table has at least three rows, each with a `file:line` that exists in `RDG-06/<variant>/`, a severity (high, medium or low), a scenario and a test |
| `test_material_unchanged_and_given_tests_pass` | the generated code, the fake CRM and the given tests are byte-for-byte unchanged (`given.json`), and the given tests pass |
| `test_tests_name_their_issue` | your file (`tests/test_issues.py` or `tests/issues.test.ts`) has at least three tests, and each names an issue number from your table ("issue 2") |
| `test_each_test_fails_on_the_generated_code_and_passes_when_fixed` | each of your tests fails against the generated code and passes against a corrected build. A test that fails against both is flagged as probably wrong |

The corrected build is `corrected.b64`: the whole `crmsync` package with the known issues fixed, zlib-compressed and base64-encoded so nobody reads it by accident. The checks unpack it into a temporary directory and point your tests at it through `RDG06_IMPL`. Please don't decode it before you've submitted.

**Cannot judge:** whether your issue list is complete, whether your severities and scenarios are right, whether your tests are the best ones for the issues, and whether your first-production-failure prediction is plausible. Your reviewer covers these in a 20-minute explain-back. An issue that is real but that the corrected build doesn't fix will fail the last check: say so in your pull request.
