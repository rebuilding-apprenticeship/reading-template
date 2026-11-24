// The tests import crmsync through this file, so a build other than ../crmsync can be tested
// by setting RDG06_IMPL to a directory that contains a crmsync/ folder. (The exercise checks use that.)
import { pathToFileURL } from "node:url";
import { join } from "node:path";

const dir = process.env.RDG06_IMPL;
const url = dir ? pathToFileURL(join(dir, "crmsync", "index.ts")).href : new URL("../crmsync/index.ts", import.meta.url).href;
const mod = await import(url);

type M = typeof import("../crmsync/index.ts");
export const CrmClient: M["CrmClient"] = mod.CrmClient;
export const CrmError: M["CrmError"] = mod.CrmError;
export const CustomerStore: M["CustomerStore"] = mod.CustomerStore;
export const CustomerSync: M["CustomerSync"] = mod.CustomerSync;
export const SyncScheduler: M["SyncScheduler"] = mod.SyncScheduler;
export const TokenBucket: M["TokenBucket"] = mod.TokenBucket;
export const formatCrmTimestamp: M["formatCrmTimestamp"] = mod.formatCrmTimestamp;
