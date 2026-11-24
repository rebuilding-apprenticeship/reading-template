// Run billing_calc on one JSON input and print the result as JSON.
//
//     node --experimental-strip-types run.ts input.json      (or - to read stdin)
//
// The input is one invoice (a JSON object), or an invoice run (a JSON list of invoices, calculated
// in order in one run). The output is the invoice, or the list of invoices. An invoice the code
// rejects comes out as {"error": "..."}.

import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { run } from "./billing_calc.ts";

/** The output for one input: an invoice, or a list of them for an invoice run. */
export function compute(data: unknown): unknown {
  if (Array.isArray(data)) return run(data);
  return run([data])[0];
}

export function dump(obj: unknown): string {
  return JSON.stringify(obj, null, 2);
}

function main(argv: string[]): number {
  if (argv.length !== 1) {
    console.error("usage: node --experimental-strip-types run.ts <input.json | ->");
    return 2;
  }
  let text: string;
  try {
    text = readFileSync(argv[0] === "-" ? 0 : argv[0], "utf8");
  } catch (e: any) {
    console.error(`can't read ${argv[0]}: ${e.code ?? e.message}`);
    return 2;
  }
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch (e: any) {
    console.error(`${argv[0]} isn't valid JSON: ${e.message}`);
    return 2;
  }
  let out: unknown;
  try {
    out = compute(data);
  } catch (e: any) {
    // the code under test crashed: say so, without a stack trace
    console.error(`billing_calc crashed: ${e?.name ?? "Error"}: ${e?.message ?? e}`);
    return 1;
  }
  console.log(dump(out));
  return 0;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  process.exitCode = main(process.argv.slice(2));
}
