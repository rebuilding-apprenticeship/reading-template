/**
 * Your edge-case inputs for configTokenizer.ts.
 *
 * Each case is a function with no arguments. Whatever it returns is recorded; if
 * it throws, the error name and message are recorded. Add your three cases to
 * `cases`, and give each a name you also use in the Predictions table of
 * RDG-01/READING-tokenizer.md. Cases whose names start with "example" don't count.
 */
import { tokenize, type Token } from "../configTokenizer.ts";

/** [kind, text] pairs, which are easier to read than Token objects. */
export const short = (tokens: Token[]) => tokens.map((t) => [t.kind, t.text]);

export const cases: Record<string, () => unknown> = {
  exampleOnePair() {
    return short(tokenize("[server]\nport = 8080\n"));
  },
};
