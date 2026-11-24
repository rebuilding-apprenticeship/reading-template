// Characterisation tests for billing_calc: pin down what the code does today, right or wrong.
//
//     node --experimental-strip-types characterise.ts record [cases.json]   fill in "expected" for each case that has none
//     node --experimental-strip-types characterise.ts check  [cases.json]   run every case and report any that differ
//
// The cases file (default: RDG-08/cases.json) is a JSON list. Each case is
//     {"name": "...", "input": <an invoice, or a list of invoices for a run>, "expected": <output>}
// `record` writes the current output into "expected" for cases where it is missing or null, and
// leaves the others alone. To re-record a case, set its "expected" to null.
// Each case is calculated in a fresh invoice run.

import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { compute, dump } from "./run.ts";

const HERE = dirname(fileURLToPath(import.meta.url));
const DEFAULT = join(HERE, "..", "cases.json");
const MAX_DIFFS = 8;
const USAGE = `usage:
  node --experimental-strip-types characterise.ts record [cases.json]
  node --experimental-strip-types characterise.ts check  [cases.json]`;

class Problem extends Error {}

function load(path: string): any[] {
  let text: string;
  try {
    text = readFileSync(path, "utf8");
  } catch {
    throw new Problem(`No cases file at ${path}. Create it (python run.py start RDG-08 does).`);
  }
  let cases: any;
  try {
    cases = JSON.parse(text);
  } catch (e: any) {
    throw new Problem(`${path} isn't valid JSON: ${e.message}`);
  }
  if (!Array.isArray(cases)) throw new Problem(`${path} should hold a JSON list of cases.`);
  cases.forEach((c: any, i: number) => {
    if (c === null || typeof c !== "object" || Array.isArray(c) || !("input" in c)) {
      throw new Problem(`Case ${i + 1} in ${path} has no "input". Each case is {"name", "input", "expected"}.`);
    }
  });
  return cases;
}

const nameOf = (c: any, i: number): string => String(c.name || `case ${i}`);
const isObj = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === "object" && !Array.isArray(v);

function short(v: unknown): string {
  const s = JSON.stringify(v);
  return s.length <= 70 ? s : s.slice(0, 67) + "...";
}

function diffs(want: any, got: any, path = ""): string[] {
  if (isObj(want) && isObj(got)) {
    const out: string[] = [];
    const keys = [...Object.keys(want), ...Object.keys(got).filter((k) => !(k in want))];
    for (const k of keys) {
      const p = path ? `${path}.${k}` : k;
      if (!(k in got)) out.push(`${p}: expected ${short(want[k])}, but it's missing`);
      else if (!(k in want)) out.push(`${p}: not expected, got ${short(got[k])}`);
      else out.push(...diffs(want[k], got[k], p));
    }
    return out;
  }
  if (Array.isArray(want) && Array.isArray(got)) {
    const out: string[] = [];
    for (let i = 0; i < Math.max(want.length, got.length); i++) {
      const p = `${path}[${i}]`;
      if (i >= got.length) out.push(`${p}: expected ${short(want[i])}, but it's missing`);
      else if (i >= want.length) out.push(`${p}: not expected, got ${short(got[i])}`);
      else out.push(...diffs(want[i], got[i], p));
    }
    return out;
  }
  if (want === got) return [];
  return [`${path || "(output)"}: expected ${short(want)}, got ${short(got)}`];
}

function record(path: string): number {
  const cases = load(path);
  let added = 0;
  for (const c of cases) {
    if (c.expected === undefined || c.expected === null) {
      c.expected = compute(c.input);
      added++;
    }
  }
  writeFileSync(path, dump(cases) + "\n");
  console.log(`Recorded ${added} case(s); ${cases.length - added} already had an expected output. Wrote ${path}.`);
  if (added) console.log("Read what was recorded before you trust it: it is what the code does, not what it should do.");
  return 0;
}

function check(path: string): number {
  const cases = load(path);
  let failed = 0;
  cases.forEach((c: any, idx: number) => {
    const i = idx + 1;
    if (c.expected === undefined || c.expected === null) {
      failed++;
      console.log(`NOT RECORDED  ${nameOf(c, i)}: no expected output yet (run record)`);
      return;
    }
    const found = diffs(c.expected, compute(c.input));
    if (found.length) {
      failed++;
      console.log(`DIFFERS       ${nameOf(c, i)}`);
      for (const line of found.slice(0, MAX_DIFFS)) console.log(`                ${line}`);
      if (found.length > MAX_DIFFS) console.log(`                ... and ${found.length - MAX_DIFFS} more`);
    }
  });
  console.log(`${cases.length} case(s): ${cases.length - failed} pass, ${failed} fail.`);
  return failed ? 1 : 0;
}

function main(argv: string[]): number {
  if (!argv.length || !["record", "check"].includes(argv[0]) || argv.length > 2) {
    console.error(USAGE);
    return 2;
  }
  const path = argv.length === 2 ? resolve(argv[1]) : DEFAULT;
  try {
    return argv[0] === "record" ? record(path) : check(path);
  } catch (e) {
    if (e instanceof Problem) {
      console.error(e.message);
      return 2;
    }
    throw e;
  }
}

process.exitCode = main(process.argv.slice(2));
