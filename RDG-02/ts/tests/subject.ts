// The tests import the library through this file, so a build other than ../impl can be
// tested by setting RDG02_IMPL to its directory. (The exercise checks use that.)
import { pathToFileURL } from "node:url";
import { join } from "node:path";

const dir = process.env.RDG02_IMPL;
const url = dir ? pathToFileURL(join(dir, "rateLimiter.ts")).href : new URL("../impl/rateLimiter.ts", import.meta.url).href;
const mod = await import(url);

export const RateLimiter: typeof import("../impl/rateLimiter.ts").RateLimiter = mod.RateLimiter;
export type { Decision } from "../impl/rateLimiter.ts";
