# RDG-07 checks

Run with `python run.py check RDG-07`. These checks look at the shape of `READING.md` and, if you wrote one, run your demonstration.

| Check | What it verifies |
|---|---|
| `test_reading_has_every_section` | every heading from the template (Orient, Data flow, State, Invariants, The race with Interleaving / What goes wrong / How I'd fix it, Failure points, What I'd test, I don't understand yet), with your own words under each |
| `test_state_table_has_every_piece_of_state` | the shared-state table has at least five rows that fill State, Written by, Read by and Protected by |
| `test_invariants_listed` | at least three invariants, one list item each |
| `test_race_has_an_interleaving` | the Interleaving has at least three numbered steps, names at least two actors (T1, T2, thread A, task B, the reaper, the timer…), and the race section gives at least one `file:line` |
| `test_code_references_exist` | every `file:line` in READING.md exists in the variant you chose |
| `test_demo_shows_the_race` | only if `RDG-07/<variant>/demo/race_demo.(py\|ts)` exists: it exits 1 on this code within 10 runs (each run has 30 s) |
| `test_demo_passes_on_a_fixed_build` | only if the demo exists: it exits 0 on all of 5 runs against a fixed build of the pool |

The fixed build ships encoded in `fixed.b64`, so that you don't read the fix by accident. The checks copy `RDG-07/<variant>/` to a temporary directory, put the fixed pool in, and run your demo there. Don't decode it before you've submitted.

Without a demo, the two demo checks are skipped. That's fine: the demonstration is optional.

**Cannot judge:** whether the state table is complete and correct, whether each invariant argument holds (or the counter-interleaving is possible), whether your interleaving is the real race, whether your fix is right and doesn't introduce a new problem, and how you found it. That is the exercise; your reviewer covers it in a 25-minute explain-back, picking one invariant for you to defend line by line.
