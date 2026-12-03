# RDG-08 checks

Run with `python run.py check RDG-08`. These checks look at the shape of `READING.md` and run your characterisation cases against the code and against ten mutants of it.

| Check | What it verifies |
|---|---|
| `test_reading_has_every_section` | every heading from the template (Rules, Near-duplicates, Magic numbers, The most dangerous comment, Refactoring plan, I don't understand yet), with your own words under each |
| `test_rule_table` | at least 12 rules, each filling When and Then |
| `test_near_duplicates_explained` | at least three rows, each with a `file:line` and How it differs, Why I think it exists, Bug or intended? filled in |
| `test_magic_number_glossary` | at least 10 rows, each with the number, a `file:line` under Where, and a name |
| `test_dangerous_comment_located` | the most dangerous comment has a `file:line` |
| `test_refactoring_plan_has_steps` | at least three numbered steps |
| `test_code_references_exist` | every `file:line` in READING.md exists in the variant you chose |
| `test_material_unchanged` | the code in `RDG-08/<variant>/` is as shipped |
| `test_cases_pass_on_the_code` | every case in `RDG-08/cases.json` has an expected output, and all pass on the code as shipped |
| `test_cases_kill_the_mutants` | your cases fail against at least 6 of 10 mutants |

A mutant is a copy of `billing_calc` with one rule changed a little: a boundary moved, a branch dropped, a constant changed. If your cases still pass against it, they don't pin that rule down. The checks copy `RDG-08/<variant>/` to a temporary directory, change one rule, and run `characterise check` on your cases there, once per mutant. They tell you how many survived, not which. The mutants ship encoded in `mutants.b64`, along with fingerprints of the material. Don't decode them before you've submitted.

**Cannot judge:** whether your rules are right and complete (your reviewer compares the table against the curator's list), whether you explained the near-duplicates and told the bug from the quirk with evidence, whether your names for the numbers say what they mean, whether you found the most dangerous comment, and whether your refactoring plan is in a safe order. That is the exercise.
