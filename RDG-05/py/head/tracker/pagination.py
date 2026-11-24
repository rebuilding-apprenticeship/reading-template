"""Opaque page tokens for list endpoints.

A token encodes where the previous page stopped. Clients must treat it as opaque: we may change
what's inside without notice.
"""

from __future__ import annotations

import base64
import binascii
import json


class BadPageToken(ValueError):
    pass


def encode_page_token(last_id: int) -> str:
    raw = json.dumps({"after": last_id}, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_page_token(token: str) -> int:
    padded = token + "=" * (-len(token) % 4)
    try:
        data = json.loads(base64.urlsafe_b64decode(padded.encode()))
        return int(data["after"])
    except (binascii.Error, UnicodeDecodeError, ValueError, KeyError, TypeError) as exc:
        raise BadPageToken(token) from exc
