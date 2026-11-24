# RDG-09 checks

Run with `python run.py check RDG-09`. This exercise is about reasoning, so the checks look only at the shape of `READING.md`. They never run the material.

| Check | What it verifies |
|---|---|
| `test_reading_has_every_section` | every heading from the template (Mapping to my FND-04, Design differences with Difference 1 and 2, The durability bug with Where / Scenario / Fix, Looked up, I don't understand yet), with your own words under each |
| `test_mapping_table_has_six_rows` | the mapping table has at least six rows that name the job, give a `file:line` in this code under "Their part", and fill "My part" |
| `test_bug_points_at_code` | the durability bug section gives at least one `file:line` |
| `test_code_references_exist` | every `file:line` naming a `.go` or `.java` file exists in the variant you chose (`RDG-09/VARIANT`), and the line is inside the file |
| `test_looked_up_list` | the "Looked up" table has at least three complete rows: feature, what you assumed, what's true, and whether you were wrong |

**Cannot judge:** whether your mapping is right, whether the two differences you chose are real design decisions and your judgement of them holds, whether you found the durability bug and your scenario could happen, whether your fix is enough, and whether you wrote "What I assumed" before you looked. Your reviewer covers all of it in a 20-minute explain-back, ideally in the language you read.
