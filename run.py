"""Reading (RDG): every command for this repository. Run `python run.py` to see them.

Works the same on macOS, Linux and Windows. Needs Python 3.11+ to start; the checks' own tools
are installed by uv (`python run.py setup`).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
COURSE = REPO / "course"  # the programme's briefs, checks and the reading protocol
TRACK = "RDG"

HELP = """Usage: python run.py <command>

  setup                          install the checks' tools (needs uv)
  doctor                         check that everything this track needs is installed
  update                         bring the programme's files up to date (never touches your work)
  start RDG-01 --variant py|ts   start an exercise: branch, the language you'll read it in, your files
                                 (RDG-09: --variant go if your language is Python, java if it's TypeScript)
  run [RDG-01] [what] [file]     run the exercise's material (see below)
  check [RDG-01]                 run an exercise's checks (default: the exercise of the current branch)
  check-all                      run the checks of every exercise you've started
  hooks                          run the current exercise's checks before each commit
  submit [RDG-01]                commit, push and print the review pull-request link

What `run` runs:
  RDG-01 lru|retry|tokenizer      your cases for one function
  RDG-02                          the test suite, your tests included
  RDG-03 A|B|C                    your reproduction script for one incident
  RDG-04 comment|close|list|tests one request and what ran (or the test suite)
  RDG-05 head|base                the PR's test suite on its head or base
  RDG-06                          the generated code's tests, yours included
  RDG-07 tests|stress|demo        the pool's tests, the stress run, or your demo
  RDG-08 examples/<file>.json     billing_calc on one input;  RDG-08 record|check  your cases.json
  RDG-09 demo|crash               the WAL store's demo, or power cuts on a pretend disk
  RDG-10 [scenarios/<file>.json]  the feature's tests, or one plan switch
  RDG-11 head|base                the multi-currency PR's test suite on its head or base"""

STUBS = {  # deliverables created from their templates by `start`, never overwriting yours
    "RDG-01": [("RDG-01/READING-function-template.md", f"RDG-01/READING-{fn}.md", fn) for fn in ("lru", "retry", "tokenizer")],
    "RDG-02": [("RDG-02/SPEC-template.md", "RDG-02/SPEC.md", None)],
    "RDG-03": [("RDG-03/INCIDENTS-template.md", "RDG-03/INCIDENTS.md", None)],
    "RDG-04": [("RDG-04/READING-template.md", "RDG-04/READING.md", None)],
    "RDG-05": [("RDG-05/REVIEW-template.md", "RDG-05/REVIEW.md", None), ("RDG-05/REVIEW-NOTES-template.md", "RDG-05/REVIEW-NOTES.md", None)],
    "RDG-06": [("RDG-06/READING-template.md", "RDG-06/READING.md", None)],
    "RDG-07": [("RDG-07/READING-template.md", "RDG-07/READING.md", None)],
    "RDG-08": [("RDG-08/READING-template.md", "RDG-08/READING.md", None), ("RDG-08/cases-template.json", "RDG-08/cases.json", None)],
    "RDG-09": [("RDG-09/READING-template.md", "RDG-09/READING.md", None)],
    "RDG-10": [("RDG-10/MEMO-template.md", "RDG-10/MEMO.md", None)],
    "RDG-11": [("RDG-11/REVIEW-PLAN-template.md", "RDG-11/REVIEW-PLAN.md", None), ("RDG-11/REVIEW-template.md", "RDG-11/REVIEW.md", None)],
    "RDG-12": [("RDG-12/NOTES-template.md", "RDG-12/NOTES.md", None)],
}


def say(msg: str) -> None:
    print(msg, flush=True)


def fail(msg: str) -> int:
    print(msg, file=sys.stderr)
    return 1


def uv() -> str:
    found = shutil.which("uv")
    if not found:
        sys.exit("uv is not installed. Install it: https://docs.astral.sh/uv/getting-started/installation/\n"
                 "Then run: python run.py setup")
    return found


def node() -> str:
    found = shutil.which("node")
    if not found:
        sys.exit("Node isn't installed. The TypeScript variant needs Node 22 or newer: https://nodejs.org/en/download")
    return found


def call(cmd: list[str], cwd: Path = REPO, env: dict | None = None) -> int:
    return subprocess.call(cmd, cwd=cwd, env={**os.environ, **(env or {})})


def in_checks(*args: str, cwd: Path = REPO) -> int:
    """Run a command with the checks' Python environment."""
    return call([uv(), "run", "--project", str(COURSE / "checks"), "--quiet", *args], cwd=cwd)


def pytest_here(cwd: Path) -> int:
    return in_checks("pytest", "-q", "-p", "no:cacheprovider", "tests", cwd=cwd)


def ts(*args: str, cwd: Path, env: dict | None = None) -> int:
    return call([node(), "--experimental-strip-types", "--no-warnings", *args], cwd=cwd, env=env)


def ts_tests(cwd: Path) -> int:
    return ts("--test", "tests/*.test.ts", cwd=cwd)


def git(*args: str, check: bool = True) -> str:
    res = subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True)
    if check and res.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{res.stderr.strip()}")
    return res.stdout.strip()


def code(arg: str) -> str | None:
    m = re.fullmatch(rf"(?:{TRACK}-?)?(\d{{1,2}})", arg.strip(), re.I)
    return f"{TRACK}-{int(m.group(1)):02d}" if m else None


def exercise(args: list[str]) -> tuple[str, list[str]]:
    """The exercise named first in args (RDG-01, rdg-01, 01 or 1), or the current branch's; and the rest of args."""
    if args and code(args[0]):
        ex, rest = code(args[0]), args[1:]
    else:
        branch = git("rev-parse", "--abbrev-ref", "HEAD", check=False)
        if not re.fullmatch(rf"{TRACK.lower()}-\d\d", branch):
            sys.exit(f"Say which exercise, e.g. python run.py check {TRACK}-01 (you're on branch '{branch}').")
        ex, rest = branch.upper(), args
    if not (COURSE / "briefs" / f"{ex}.md").exists():
        sys.exit(f"No exercise called {ex}. See course/briefs/.")
    return ex, rest


def started() -> list[str]:
    path = REPO / ".exercises"
    return [l.strip() for l in path.read_text().splitlines() if l.strip()] if path.exists() else []


def checks_dir(ex: str) -> Path:
    return COURSE / "checks" / ex.lower().replace("-", "")


def variant_of(ex: str) -> str:
    path = REPO / ex / "VARIANT"
    if not path.exists():
        sys.exit(f"Choose a variant first: python run.py start {ex} --variant py (or ts)")
    return path.read_text().strip()


# Commands ------------------------------------------------------------------------------------


def cmd_setup(args: list[str]) -> int:
    if call([uv(), "sync", "--project", "course/checks", "--quiet"]) != 0:
        return fail("Installing the checks' tools failed. Run `python run.py doctor` to see what's missing.")
    say(f"Ready. Next: python run.py start {TRACK}-01 --variant py   (or --variant ts)")
    return 0


def cmd_start(args: list[str]) -> int:
    if not args or not code(args[0]):
        return fail(f"Say which exercise: python run.py start {TRACK}-01 --variant py")
    ex, rest = exercise(args)
    variant = rest[rest.index("--variant") + 1] if "--variant" in rest and rest.index("--variant") + 1 < len(rest) else None
    if variant is None and (REPO / ex / "VARIANT").exists():
        variant = variant_of(ex)
    allowed = ("go", "java") if ex == "RDG-09" else ("py", "ts")
    if variant not in allowed:
        if ex == "RDG-09":
            return fail("Choose the language you'll read: --variant go (if your language is Python) or --variant java "
                        "(if it's TypeScript). You read a language that isn't your own.")
        return fail(f"Choose the language you'll read this exercise in: python run.py start {ex} --variant py (or ts)")

    if ex not in started():
        with open(REPO / ".exercises", "a") as f:
            f.write(ex + "\n")
    if git("rev-parse", "--git-dir", check=False):
        branch = ex.lower()
        exists = subprocess.run(["git", "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"], cwd=REPO).returncode == 0
        git("switch", "--quiet", *([] if exists else ["-c"]), branch)
        say(f"On branch {branch}.")
    vfile = REPO / ex / "VARIANT"
    if vfile.exists() and vfile.read_text().strip() != variant:
        say(f"Note: {ex} was started as '{vfile.read_text().strip()}'. Switching it to '{variant}'.")
    vfile.write_text(variant + "\n")
    for template, dest, fn in STUBS.get(ex, []):
        if not (REPO / dest).exists():
            text = (REPO / template).read_text()
            (REPO / dest).write_text(text.replace("<function>", fn) if fn else text)
            say(f"Created {dest}")
    say(f"\nVariant: {variant} (material in {ex}/{variant}/)\nBrief:   course/briefs/{ex}.md\n"
        f"When you're ready: python run.py check {ex}")
    return 0


def cmd_run(args: list[str]) -> int:
    ex, rest = exercise(args)
    v = variant_of(ex)
    what = rest[0] if rest else ""
    here = REPO / ex / v
    py = v == "py"

    def choose(options: list[str], usage: str) -> str:
        if what not in options:
            sys.exit(usage)
        return what

    if ex == "RDG-01":
        fn = choose(["lru", "retry", "tokenizer"], "Say which function: python run.py run RDG-01 lru (or retry, tokenizer)")
        return call([sys.executable, "scratch/run.py", fn], cwd=here) if py else ts("scratch/run.ts", fn, cwd=here)
    if ex == "RDG-02":
        return in_checks("pytest", "-q", "-p", "no:cacheprovider", "RDG-02/py/tests") if py else ts_tests(here)
    if ex == "RDG-03":
        inc = choose(["A", "B", "C"], "Say which incident: python run.py run RDG-03 A (or B, C)")
        script = here / "repro" / f"incident_{inc}.{v}"
        if not script.exists():
            return fail(f"No RDG-03/{v}/repro/{script.name} yet. Write it first (see RDG-03/{v}/README.md).")
        out = here / "repro-out" / inc
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        say(f"Logs go to RDG-03/{v}/repro-out/{inc}/")
        env = {"REPRO_OUT": str(out)}
        if py:
            return call([sys.executable, str(script.relative_to(here))], cwd=here, env={**env, "PYTHONPATH": "."})
        return ts(str(script.relative_to(here)), cwd=here, env=env)
    if ex == "RDG-04":
        req = choose(["comment", "close", "list", "tests"],
                     "Say which request: python run.py run RDG-04 comment (or close, list; tests runs the test suite)")
        if req == "tests":
            return pytest_here(here) if py else ts_tests(here)
        return call([sys.executable, "scripts/try_request.py", req], cwd=here) if py else ts("scripts/tryRequest.ts", req, cwd=here)
    if ex in ("RDG-05", "RDG-11"):
        side = what or "head"
        if side not in ("base", "head"):
            return fail(f"Say base or head: python run.py run {ex} head")
        say(f"Running the test suite on the PR's {side} ({v}).")
        return pytest_here(here / side) if py else ts_tests(here / side)
    if ex == "RDG-06":
        return pytest_here(here) if py else ts_tests(here)
    if ex == "RDG-07":
        mode = what or "tests"
        if mode == "tests":
            return pytest_here(here) if py else ts_tests(here)
        if mode == "stress":
            return call([sys.executable, "stress.py"], cwd=here) if py else ts("stress.ts", cwd=here)
        if mode == "demo":
            demo = here / "demo" / f"race_demo.{v}"
            if not demo.exists():
                return fail(f"No RDG-07/{v}/demo/{demo.name} yet. It's optional; see course/briefs/RDG-07.md.")
            return call([sys.executable, "demo/race_demo.py"], cwd=here, env={"PYTHONPATH": "."}) if py else ts("demo/race_demo.ts", cwd=here)
        return fail("Say tests, stress or demo: python run.py run RDG-07 stress")
    if ex == "RDG-08":
        def find(name: str) -> Path:
            for p in (Path(name), REPO / name, REPO / "RDG-08" / name):
                if p.is_file():
                    return p.resolve()
            sys.exit(f"No file {name} (looked from the repo root and from RDG-08/).")
        if what in ("record", "check"):
            cases = find(rest[1]) if len(rest) > 1 else REPO / "RDG-08" / "cases.json"
            return call([sys.executable, "RDG-08/py/characterise.py", what, str(cases)]) if py else \
                ts("RDG-08/ts/characterise.ts", what, str(cases), cwd=REPO)
        if not what:
            return fail("Say which input: python run.py run RDG-08 examples/team-monthly.json (see RDG-08/examples/), "
                        "or record / check for your cases.json")
        file = find(what)
        return call([sys.executable, "RDG-08/py/run.py", str(file)]) if py else ts("RDG-08/ts/run.ts", str(file), cwd=REPO)
    if ex == "RDG-09":
        return run_rdg09(v, what or "demo")
    if ex == "RDG-10":
        if what:
            if not (here / what).is_file():
                return fail(f"No scenario file RDG-10/{v}/{what}. Give a path relative to RDG-10/{v}/, e.g. scenarios/monthly-upgrade.json")
            return call([sys.executable, "try_switch.py", what], cwd=here) if py else ts("tryswitch.ts", what, cwd=here)
        return pytest_here(here) if py else ts_tests(here)
    if ex == "RDG-12":
        say("RDG-12's codebase appears at the start of the session. Nothing to run before then.\n"
            "To practise, see RDG-12/PREPARATION.md.")
        return 0
    return fail(f"Nothing to run for {ex}.")


def run_rdg09(variant: str, mode: str) -> int:
    """The WAL store's demo in Go or Java, with your own Go 1.22+ or JDK 17+ (both are in the codespace)."""
    if mode not in ("demo", "crash"):
        return fail("Say demo or crash: python run.py run RDG-09 crash")
    here = REPO / "RDG-09" / variant
    captured = f"RDG-09/{variant}/expected-output/{mode}.txt"
    if variant == "go":
        if not shutil.which("go"):
            return fail(f"Go isn't installed. Use your codespace, install Go 1.22+ (https://go.dev/dl/), or read {captured}.")
        return call(["go", "run", "./cmd/demo", mode], cwd=here, env={"GOTOOLCHAIN": "local", "GOFLAGS": "-buildvcs=false"})
    if not (shutil.which("javac") and shutil.which("java")):
        return fail(f"No JDK found. Use your codespace, install JDK 17+ (https://adoptium.net/), or read {captured}.")
    import tempfile
    with tempfile.TemporaryDirectory() as out:
        sources = [str(p) for p in (here / "src").rglob("*.java")]
        if call(["javac", "-d", out, *sources]) != 0:
            return 1
        return call(["java", "-cp", out, "demo.Main", mode])


def cmd_check(args: list[str]) -> int:
    ex, rest = exercise(args)
    if not checks_dir(ex).is_dir():
        return fail(f"No checks for {ex} yet.")
    return in_checks("pytest", str(checks_dir(ex).relative_to(REPO)), *rest)


def cmd_check_all(args: list[str]) -> int:
    if not started():
        return fail(f"No exercises started yet. Run: python run.py start {TRACK}-01 --variant py")
    status = 0
    for ex in started():
        say(f"== {ex}")
        status |= cmd_check([ex]) != 0
    return status


def cmd_check_ci(args: list[str]) -> int:
    return in_checks("python", "course/checks/harness/ci.py")


def cmd_hooks(args: list[str]) -> int:
    git("config", "core.hooksPath", ".githooks")
    say("Installed: each commit on an exercise branch runs that exercise's checks. Skip once with git commit --no-verify.")
    return 0


def cmd_submit(args: list[str]) -> int:
    ex, _ = exercise(args)
    branch = ex.lower()
    deliverables = checks_dir(ex) / "deliverables.txt"
    if deliverables.exists():
        missing = [f.strip() for f in deliverables.read_text().splitlines()
                   if f.strip() and not f.startswith("#") and not (REPO / f.strip()).exists()]
        if missing:
            return fail("Not submitted. These deliverables are missing: " + " ".join(missing))
    current = git("rev-parse", "--abbrev-ref", "HEAD")
    if current != branch:
        return fail(f"You're on '{current}'. Submit from the exercise branch: git switch {branch}")
    say(f"Running the {ex} checks first (they don't block submitting; your reviewer sees the result either way)…")
    if cmd_check([ex]) != 0:
        say("Some checks fail. Submitting anyway. Say why in the pull request.")
    report = checks_dir(ex) / "report.py"
    if report.exists() and in_checks("python", str(report.relative_to(REPO))) == 0:
        say(f"Wrote the reviewer report for {ex}.")
    git("add", "-A")
    if subprocess.run(["git", "diff", "--cached", "--quiet"], cwd=REPO).returncode != 0:
        git("commit", "--quiet", "-m", f"{ex}: submit for review")
    n = len(git("tag", "--list", f"{branch}-submitted-*").split())
    tag = f"{branch}-submitted-{n + 1}"
    git("tag", tag)
    git("push", "--quiet", "-u", "origin", branch)
    git("push", "--quiet", "origin", tag)
    remote = re.sub(r"\.git$", "", re.sub(r"^git@github\.com:", "https://github.com/", git("remote", "get-url", "origin")))
    say(f"\nSubmitted {ex} as {tag}.\n"
        f"Open the review pull request (first submission only): {remote}/compare/main...{branch}?expand=1\n"
        f"Then mark {ex} as submitted on the website. That reveals the post-submission notes.")
    return 0


def version(cmd: list[str], pattern: str) -> int | None:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return None
    m = re.search(pattern, out.stdout + out.stderr)
    return int(m.group(1)) if m else None


def cmd_doctor(args: list[str]) -> int:
    problems = 0

    def row(ok: bool | None, what: str, fix: str = "") -> None:
        nonlocal problems
        print({True: "ok  ", False: "FIX ", None: "note"}[ok] + " " + what + (f"\n       {fix}" if fix and ok is not True else ""))
        problems += ok is False

    variants = {(REPO / ex / "VARIANT").read_text().strip() for ex in started() if (REPO / ex / "VARIANT").exists()}
    row(None, "running in a GitHub codespace" if os.environ.get("CODESPACES") else f"running on your own machine ({sys.platform})")
    row(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]}", "Install Python 3.11 or newer.")
    row(shutil.which("git") is not None, "git", "Install git: https://git-scm.com/downloads")
    row(shutil.which("uv") is not None, "uv", "Install uv: https://docs.astral.sh/uv/getting-started/installation/")
    row((COURSE / "checks" / ".venv").exists(), "the checks' tools are installed", "Run: python run.py setup")
    major = version(["node", "--version"], r"v(\d+)") if shutil.which("node") else None
    need_node = "ts" in variants
    row(major is not None and major >= 22 or (None if not need_node else False),
        f"Node {major}" if major else "Node isn't installed (needed for the TypeScript variant)",
        "Install Node 22 or newer: https://nodejs.org/en/download")
    go = version(["go", "env", "GOVERSION"], r"go1\.(\d+)") if shutil.which("go") else None
    java = version(["javac", "-version"], r"javac (\d+)") if shutil.which("javac") else None
    row(None if go is None else go >= 22, f"Go 1.{go}" if go else "Go isn't installed (RDG-09 for Python readers; or read the captured output)",
        "Install Go 1.22+: https://go.dev/dl/")
    row(None if java is None else java >= 17, f"JDK {java}" if java else "No JDK (RDG-09 for TypeScript readers; or read the captured output)",
        "Install JDK 17+: https://adoptium.net/")
    free_gb = shutil.disk_usage(REPO).free / 1e9
    row(free_gb >= 1, f"{free_gb:.0f} GB free on disk", "Free up at least 1 GB.")
    print("\nAll set." if problems == 0 else f"\n{problems} thing(s) to fix above.")
    programme_note()
    return 1 if problems else 0


def programme():
    """The shared updater and this copy's template (.programme/), or (None, None) in a copy made before it existed."""
    import importlib.util
    import json
    if not (REPO / ".programme" / "update.py").exists():
        return None, None
    try:
        template = json.loads((REPO / ".programme" / "manifest.json").read_text())["template"]
    except (OSError, ValueError, KeyError):
        template = "rebuilding-apprenticeship/reading-template"  # a copy made before manifests: update.py was fetched by hand
    spec = importlib.util.spec_from_file_location("programme_update", REPO / ".programme" / "update.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, template


def programme_note() -> None:
    """For doctor: say so if the programme's files have changed since this copy was made or last updated."""
    module, template = programme()
    if module and module.newer_version(REPO, template):
        print("\nnote The programme's files have been updated since your copy. Run: python run.py update")


def cmd_update(args: list[str]) -> int:
    module, template = programme()
    if not module:
        return fail("This repository can't update itself: it was made before `python run.py update` existed, or it's an "
                    "advanced-tier repository. Ask in your cohort's channel.")
    return module.main(REPO, template, args)


COMMANDS = {"setup": cmd_setup, "doctor": cmd_doctor, "start": cmd_start, "run": cmd_run, "check": cmd_check,
            "check-all": cmd_check_all, "check-ci": cmd_check_ci, "hooks": cmd_hooks, "submit": cmd_submit, "update": cmd_update}


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help", "help"):
        say(HELP)
        return 0
    if argv[0] not in COMMANDS:
        return fail(f"Unknown command '{argv[0]}'.\n\n{HELP}")
    return COMMANDS[argv[0]](argv[1:])


if __name__ == "__main__":
    if sys.version_info < (3, 11):
        sys.exit(f"This needs Python 3.11 or newer; this is {sys.version.split()[0]}. Run `python3 run.py`, or install a newer Python.")
    sys.exit(main(sys.argv[1:]))
