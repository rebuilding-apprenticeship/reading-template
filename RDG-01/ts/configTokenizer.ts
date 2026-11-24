/**
 * Tokeniser for the service's `.conf` files, an INI dialect.
 *
 *     # comments run to the end of the line
 *     [server]
 *     host = 0.0.0.0
 *     banner = "edge \"west\""   # quoted values take backslash escapes
 *
 * The parser (not shown) turns the token stream into nested objects.
 */

const KEY_CHARS = /[A-Za-z0-9_.-]/;
const ESCAPES: Record<string, string> = { n: "\n", t: "\t", '"': '"', "\\": "\\" };

export interface Token {
  kind: "section" | "key" | "value";
  text: string;
  line: number;
}

export class ConfigSyntaxError extends Error {
  readonly line: number;
  readonly col: number;
  constructor(message: string, line: number, col: number) {
    super(`line ${line}, col ${col}: ${message}`);
    this.name = "ConfigSyntaxError";
    this.line = line;
    this.col = col;
  }
}

/**
 * Split a config file into section, key and value tokens.
 *
 * Blank lines and comments (`#` to the end of the line) are skipped. Values are
 * either bare, with surrounding whitespace trimmed, or double-quoted with
 * backslash escapes. Throws ConfigSyntaxError on a malformed line.
 */
export function tokenize(source: string): Token[] {
  const tokens: Token[] = [];
  source.split("\n").forEach((raw, idx) => {
    const lineno = idx + 1;
    const line = raw.trim();
    if (line === "" || line.startsWith("#")) return;
    const indent = raw.length - raw.trimStart().length;
    if (line.startsWith("[")) {
      const end = line.indexOf("]");
      if (end === -1) throw new ConfigSyntaxError("unclosed section header", lineno, indent + 1);
      tokens.push({ kind: "section", text: line.slice(1, end).trim(), line: lineno });
      return;
    }
    let i = 0;
    while (i < line.length && KEY_CHARS.test(line[i])) i++;
    const key = line.slice(0, i);
    let rest = line.slice(i).trimStart();
    if (key === "" || !rest.startsWith("=")) {
      throw new ConfigSyntaxError("expected key = value", lineno, indent + i + 1);
    }
    tokens.push({ kind: "key", text: key.toLowerCase(), line: lineno });
    const valueAt = line.length - rest.slice(1).trimStart().length;
    rest = rest.slice(1).trimStart();
    let value: string;
    if (rest.startsWith('"')) {
      const [text, used] = quoted(rest, lineno, indent + valueAt + 1);
      const trailing = rest.slice(used).trim();
      if (trailing !== "" && !trailing.startsWith("#")) {
        throw new ConfigSyntaxError("unexpected text after closing quote", lineno, indent + valueAt + used + 1);
      }
      value = text;
    } else {
      value = stripComment(rest).trimEnd();
    }
    tokens.push({ kind: "value", text: value, line: lineno });
  });
  return tokens;
}

function stripComment(text: string): string {
  for (let i = 0; i < text.length; i++) {
    if (text[i] === "#" && (i === 0 || text[i - 1] === " " || text[i - 1] === "\t")) return text.slice(0, i);
  }
  return text;
}

function quoted(text: string, lineno: number, col: number): [string, number] {
  let out = "";
  let i = 1;
  while (i < text.length) {
    const ch = text[i];
    if (ch === "\\" && i + 1 < text.length) {
      out += ESCAPES[text[i + 1]] ?? "\\" + text[i + 1];
      i += 2;
      continue;
    }
    if (ch === '"') return [out, i + 1];
    out += ch;
    i++;
  }
  throw new ConfigSyntaxError("unterminated string", lineno, col);
}
