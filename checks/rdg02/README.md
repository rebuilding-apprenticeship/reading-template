# RDG-02 checks

Run with `python run.py check RDG-02`. These checks look at the shape of your spec and run your two tests.

| Check | What it verifies |
|---|---|
| `test_spec_has_every_part` | `SPEC.md` has API, Behaviour, Gaps, New tests and Spec vs reality, each with your own words |
| `test_gap_list_has_five` | the Gaps section is a list of at least five items |
| `test_given_suite_unchanged_and_passing` | the shipped tests are byte-for-byte unchanged and pass against `impl/` |
| `test_new_tests_pass_against_the_implementation` | your file (`tests/test_gaps.py` or `tests/gaps.test.ts`) has at least two tests and they pass against `impl/` |
| `test_new_tests_say_which_gap` | each new test names the gap it closes ("gap 2"), and that gap number exists in your list |
| `test_each_new_test_closes_a_gap` | each new test fails against at least one **alternative build**: an implementation that passes the whole given suite but decides an untested behaviour differently. A test that passes against all of them doesn't pin down anything the suite didn't already |

The alternative builds are made from `impl/alternatives.json`, inside the folder you don't open until you've submitted steps 1–3. The checks build them in a temporary directory; you never need to look at them.

**Cannot judge:** whether your spec is accurate to the tests, whether you told "tested" from "inferred", whether your gaps are the important ones and your two-implementation examples hold, whether your tests are the best two, and what you learned from the implementation. Your reviewer covers these, with a 15-minute explain-back on the gap list. A real gap that none of the alternatives happens to cover will fail the last check: say so in your pull request.
