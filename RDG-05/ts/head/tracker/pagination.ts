// Opaque page tokens for list endpoints.
//
// A token encodes where the previous page stopped. Clients must treat it as opaque: we may change
// what's inside without notice.

export class BadPageToken extends Error {}

export function encodePageToken(lastId: number): string {
  return Buffer.from(JSON.stringify({ after: lastId })).toString("base64url");
}

export function decodePageToken(token: string): number {
  try {
    const data = JSON.parse(Buffer.from(token, "base64url").toString("utf8"));
    const after = Number(data.after);
    if (!Number.isInteger(after)) throw new Error("not an integer");
    return after;
  } catch {
    throw new BadPageToken(token);
  }
}
