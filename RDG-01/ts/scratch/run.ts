/**
 * Scratch harness: run your edge-case inputs and record what actually happened.
 *
 *     node --experimental-strip-types scratch/run.ts lru    (from RDG-01/ts/, or from the repo root: python run.py run RDG-01 lru)
 *
 * It runs every function in `cases` from scratch/cases_<name>.ts, prints each
 * result, and writes the same lines to RDG-01/runs/<name>.txt with the commit you
 * ran at. Commit your predictions BEFORE you run this: the checks look for that order.
 */
import { execFileSync } from "node:child_process";
import { appendFileSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { inspect } from "node:util";

const HERE = dirname(fileURLToPath(import.meta.url));
const EXERCISE_DIR = join(HERE, "..", "..");
const NAMES = ["lru", "retry", "tokenizer"];

function git(...args: string[]): string {
  try {
    return execFileSync("git", args, { cwd: EXERCISE_DIR, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] }).trim();
  } catch {
    return "";
  }
}

async function describe(fn: () => unknown): Promise<string> {
  try {
    return "-> " + inspect(await fn(), { depth: 6, breakLength: Infinity });
  } catch (err) {
    if (err instanceof Error) return `raised ${err.name}: ${err.message}`;
    return `raised ${inspect(err)}`;
  }
}

const name = process.argv[2];
if (!NAMES.includes(name)) {
  console.log(`usage: node --experimental-strip-types scratch/run.ts ${NAMES.join("|")}`);
  process.exit(2);
}
const { cases } = (await import(`./cases_${name}.ts`)) as { cases: Record<string, () => unknown> };

const reading = `READING-${name}.md`;
const commit = git("rev-parse", "--short", "HEAD") || "none";
const dirty = git("status", "--porcelain", "--", reading) ? "yes" : "no";
if (dirty === "yes") {
  console.log(`Warning: ${reading} has changes that aren't committed. The brief asks you to commit your`);
  console.log("predictions before running. This run is recorded with uncommitted=yes.\n");
}

const stamp = new Date().toISOString().replace(/\.\d+Z$/, "Z");
const lines = [`# run ${stamp} variant=ts function=${name} commit=${commit} uncommitted=${dirty}`];
for (const [caseName, fn] of Object.entries(cases)) {
  lines.push(`case ${caseName} ${await describe(fn)}`);
}
console.log(lines.slice(1).join("\n"));

mkdirSync(join(EXERCISE_DIR, "runs"), { recursive: true });
appendFileSync(join(EXERCISE_DIR, "runs", `${name}.txt`), lines.join("\n") + "\n");
console.log(`\nRecorded in RDG-01/runs/${name}.txt. Now fill in the Actual column of ${reading}.`);
