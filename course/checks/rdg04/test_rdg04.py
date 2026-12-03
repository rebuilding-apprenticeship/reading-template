"""RDG-04 · Tracing a request through an unfamiliar codebase.

What these checks verify (structure, plus whether your references are on the path):
  1. READING.md has every section, in your own words, and names one of the three endpoints.
  2. The Data flow call chain has at least 10 numbered hops, each with a file:line.
  3. Every file:line anywhere in READING.md exists in the code you were given.
  4. Most of your hops lie on the curator's reference path for that endpoint, and together they cover
     a good part of it. (Alternative valid paths are allowed: any line inside a function on the path counts.)
  5. The call chain names the SQL that is sent.
  6. There is a sequence diagram with at least six messages, and "Most likely bug" points at code.

What they cannot judge (your reviewer will): whether each hop says the right thing about the data,
the state and failure analysis, your diagram's accuracy, and whether your most likely bug is a good bet.
"""

from __future__ import annotations

import re

import pytest

from harness import markdown as md
from rdg04 import common

SECTIONS = {
    ("endpoint",): "Endpoint",
    ("orient",): "1. Orient",
    ("data flow",): "2. Data flow",
    ("sequence",): "Sequence diagram",
    ("state",): "3. State",
    ("failure",): "4. Failure points & assumptions",
    ("what i d test", "what id test"): "5. What I'd test",
    ("most likely bug", "likely bug"): "Most likely bug",
    ("after running", "after i ran"): "After running it",
    ("dont understand", "don t understand", "not understand"): "I don't understand yet",
}
MIN_HOPS = 10
MIN_ON_PATH = 0.6
MIN_COVERAGE = 0.4
MIN_SQL = 3
MIN_ARROWS = 6
SQL = re.compile(r"\b(SELECT\b.+\bFROM|INSERT\s+(OR\s+\w+\s+)?INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|BEGIN|COMMIT)\b", re.I)
ARROW = re.compile(r"(-+>>?|=+>|<-+|->>|-x|--\))")


def _text() -> str:
    if not common.READING.exists():
        pytest.fail(
            "RDG-04/READING.md doesn't exist yet.\nFix: python run.py start RDG-04 --variant py (or ts) creates it from the template.",
            pytrace=False,
        )
    return common.READING.read_text(encoding="utf-8")


def _endpoint() -> str:
    found = common.endpoint_of(_text())
    if len(found) != 1:
        pytest.fail(
            "The Endpoint section of RDG-04/READING.md should name exactly one of the three endpoints"
            f" ({'none found' if not found else 'found ' + ', '.join(found)}).\n"
            "Expected one of:\n  " + "\n  ".join(common.ENDPOINTS.values()),
            pytrace=False,
        )
    return found[0]


def test_reading_has_every_section():
    secs = md.sections(_text())
    tmpl = md.sections(common.template())
    missing, empty = [], []
    for keys, name in SECTIONS.items():
        sec = md.find(secs, *keys)
        if sec is None:
            missing.append(name)
            continue
        t = md.find(tmpl, *keys)
        if not md.own_words(sec, t.text if t else ""):
            empty.append(name)
    assert not missing, f"RDG-04/READING.md has no heading for: {', '.join(missing)}.\nExpected the headings from RDG-04/READING-template.md."
    assert not empty, f"RDG-04/READING.md has nothing of yours yet under: {', '.join(empty)}."


def test_endpoint_named():
    assert _endpoint() in common.ENDPOINTS


def test_call_chain_has_enough_hops(rdg04_variant):
    items = common.chain_items(_text())
    with_refs = [i for i in items if common.CODE_REF.search(i)]
    assert len(with_refs) >= MIN_HOPS, (
        f"The Data flow call chain has {len(with_refs)} numbered hop(s) with a file:line; expected at least {MIN_HOPS}.\n"
        "Expected one numbered item per hop, each with a reference like tracker/web/routing.py:57.\n"
        "Every hop counts: the framework, each middleware, the router, decorators, the handler, the service, "
        "each repository call, and anything that runs after the response."
    )


def test_references_exist(rdg04_variant):
    refs = common.refs_in(rdg04_variant, md.strip_comments(_text()))
    tmpl = set(re.findall(common.CODE_REF, common.template()))
    bad = [r.problem for r in refs if r.problem and not any(r.raw.startswith(f"{p}:{a}") for p, a, _ in tmpl)]
    assert not bad, (
        f"These references in RDG-04/READING.md don't point at code in RDG-04/{rdg04_variant}/:\n  " + "\n  ".join(bad)
        + "\nExpected file:line with the path from your variant's folder, e.g. tracker/api/issues.py:20."
    )


def test_chain_follows_the_reference_path(rdg04_variant):
    endpoint = _endpoint()
    cov = common.coverage(rdg04_variant, endpoint, _text())
    if cov.items == 0:
        pytest.fail("The call chain has no file:line references yet, so there's nothing to compare with the path.", pytrace=False)
    share = cov.on_path / cov.items
    covered = len(cov.hit) / cov.total
    assert share >= MIN_ON_PATH, (
        f"{cov.on_path} of your {cov.items} hops point at code on the path of {common.ENDPOINTS[endpoint]}; "
        f"expected at least {MIN_ON_PATH:.0%}.\n"
        "Check that you traced the endpoint you named, and that each reference points into the function that "
        "handles that hop (any line of it counts), not at an import or a definition elsewhere."
    )
    assert covered >= MIN_COVERAGE, (
        f"Your chain reaches {len(cov.hit)} of the {cov.total} hops on the reference path ({covered:.0%}); "
        f"expected at least {MIN_COVERAGE:.0%}.\n"
        "The usual gaps: the framework layer before your first handler, middleware, the decorators stacked on the "
        "handler, the repository calls, and work that happens after the response is sent."
    )


def test_sql_is_named():
    sec = md.find(md.sections(_text()), "data flow")
    found = [l for l in (sec.lines if sec else []) if SQL.search(l)]
    assert len(found) >= MIN_SQL, (
        f"The Data flow section names {len(found)} SQL statement(s); expected at least {MIN_SQL}.\n"
        "Expected the SQL each repository call sends, e.g. `SELECT … FROM issues WHERE …`, at the hop that sends it."
    )


def test_sequence_diagram():
    sec = md.find(md.sections(_text()), "sequence")
    if sec is None:
        pytest.fail("RDG-04/READING.md has no Sequence diagram section.", pytrace=False)
    blocks = re.findall(r"```[^\n]*\n(.*?)```", sec.text, re.S)
    arrows = [l for b in blocks for l in b.splitlines() if ARROW.search(l)]
    assert len(arrows) >= MIN_ARROWS, (
        f"The sequence diagram has {len(arrows)} message line(s) with an arrow; expected at least {MIN_ARROWS}.\n"
        "Expected a code block (Mermaid sequenceDiagram, or ASCII) with one arrow per message, e.g. Router->>Handler: create_comment."
    )


def test_most_likely_bug_points_at_code(rdg04_variant):
    sec = md.find(md.sections(_text()), "most likely bug", "likely bug")
    refs = [r for r in common.refs_in(rdg04_variant, sec.text if sec else "") if r.problem is None]
    assert refs, (
        "'Most likely bug' has no file:line that exists in the code.\n"
        "Expected the place you'd bet on, as file:line, then why, then how you'd check it."
    )
    words = len(re.findall(r"\w+", " ".join(md.own_words(sec))))
    assert words >= 30, f"'Most likely bug' has {words} words; expected at least 30: where, why, and how you'd check it."


@pytest.mark.parametrize("name,keys,minimum", [("3. State", ("state",), 3), ("4. Failure points", ("failure",), 3), ("5. What I'd test", ("what i d test", "what id test"), 3)])
def test_tables_filled(name, keys, minimum):
    sec = md.find(md.sections(_text()), *keys)
    rows = [r for r in md.table(sec)] if sec else []
    full = [r for r in rows if all(md.filled(v) for v in r.values())]
    assert len(full) >= minimum, (
        f"The table under '{name}' has {len(full)} complete row(s); expected at least {minimum}, with every column filled."
    )
