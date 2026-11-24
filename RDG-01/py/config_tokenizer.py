"""Tokeniser for the service's ``.conf`` files, an INI dialect.

    # comments run to the end of the line
    [server]
    host = 0.0.0.0
    banner = "edge \\"west\\""   # quoted values take backslash escapes

The parser (not shown) turns the token stream into nested dictionaries.
"""

from __future__ import annotations

from dataclasses import dataclass

KEY_CHARS = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_.-")
ESCAPES = {"n": "\n", "t": "\t", '"': '"', "\\": "\\"}


@dataclass(frozen=True)
class Token:
    kind: str  # "section" | "key" | "value"
    text: str
    line: int


class ConfigSyntaxError(ValueError):
    def __init__(self, message: str, line: int, col: int) -> None:
        super().__init__(f"line {line}, col {col}: {message}")
        self.line = line
        self.col = col


def tokenize(source: str) -> list[Token]:
    """Split a config file into section, key and value tokens.

    Blank lines and comments (``#`` to the end of the line) are skipped. Values are
    either bare, with surrounding whitespace trimmed, or double-quoted with
    backslash escapes. Raises ConfigSyntaxError on a malformed line.
    """
    tokens: list[Token] = []
    for lineno, raw in enumerate(source.split("\n"), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        if line.startswith("["):
            end = line.find("]")
            if end == -1:
                raise ConfigSyntaxError("unclosed section header", lineno, indent + 1)
            tokens.append(Token("section", line[1:end].strip(), lineno))
            continue
        i = 0
        while i < len(line) and line[i] in KEY_CHARS:
            i += 1
        key, rest = line[:i], line[i:].lstrip()
        if not key or not rest.startswith("="):
            raise ConfigSyntaxError("expected key = value", lineno, indent + i + 1)
        tokens.append(Token("key", key.lower(), lineno))
        value_at = len(line) - len(rest[1:].lstrip())
        rest = rest[1:].lstrip()
        if rest.startswith('"'):
            value, used = _quoted(rest, lineno, indent + value_at + 1)
            trailing = rest[used:].strip()
            if trailing and not trailing.startswith("#"):
                raise ConfigSyntaxError("unexpected text after closing quote", lineno, indent + value_at + used + 1)
        else:
            value = _strip_comment(rest).rstrip()
        tokens.append(Token("value", value, lineno))
    return tokens


def _strip_comment(text: str) -> str:
    for i, ch in enumerate(text):
        if ch == "#" and (i == 0 or text[i - 1] in " \t"):
            return text[:i]
    return text


def _quoted(text: str, lineno: int, col: int) -> tuple[str, int]:
    out: list[str] = []
    i = 1
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            out.append(ESCAPES.get(text[i + 1], "\\" + text[i + 1]))
            i += 2
            continue
        if ch == '"':
            return "".join(out), i + 1
        out.append(ch)
        i += 1
    raise ConfigSyntaxError("unterminated string", lineno, col)
