// Stress run for the pool: many concurrent tasks, a small pool, short timeouts, slow session resets.
//
// Run it AFTER your write-up:  python run.py run RDG-07 stress
// It prints what it saw and exits 1 if the pool broke one of its own invariants, 0 otherwise.
// Races are probabilistic: a clean run proves nothing, and a failing run proves something.
//
// Settings (environment variables): STRESS_SECONDS (default 3), STRESS_TASKS (default 10),
// STRESS_SEED (default: random).
import { FakeDatabase } from "./pool/fakedb.ts";
import { Pool, PoolTimeout } from "./pool/pool.ts";

const SECONDS = Number(process.env.STRESS_SECONDS ?? "3");
const TASKS = Number(process.env.STRESS_TASKS ?? "10");
const SEED = Number(process.env.STRESS_SEED || Math.floor(Math.random() * 2 ** 30));
const MAX_SIZE = 4;

// A small seeded generator (mulberry32), so a seed names a run.
let state = SEED >>> 0;
function random(): number {
  state = (state + 0x6d2b79f5) >>> 0;
  let t = state;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}
const jitter = (low: number, high: number): number => low + random() * (high - low);
const sleep = (ms: number): Promise<void> => new Promise((resolve) => setTimeout(resolve, ms));

async function main(): Promise<number> {
  const db = new FakeDatabase();
  db.resetLatency = () => jitter(0, 2);
  const pool = new Pool(() => db.connect(), { maxSize: MAX_SIZE, minIdle: 0 }, { startReaper: false });
  const stop = performance.now() + SECONDS * 1000;
  const counts = { ok: 0, timeouts: 0, errors: 0 };

  const worker = async (): Promise<void> => {
    while (performance.now() < stop) {
      let conn;
      try {
        conn = await pool.acquire(jitter(2, 20));
      } catch (err) {
        if (err instanceof PoolTimeout) counts.timeouts += 1;
        else counts.errors += 1;
        continue;
      }
      try {
        await conn.execute("BEGIN");
        await sleep(jitter(0, 4));
      } finally {
        await pool.release(conn);
      }
      counts.ok += 1;
    }
  };

  console.log(`stress: ${TASKS} tasks, maxSize=${MAX_SIZE}, ${SECONDS}s, seed=${SEED}`);
  await Promise.all(Array.from({ length: TASKS }, worker));
  await sleep(50); // let any release still resetting a connection finish

  const s = pool.stats();
  console.log(`stress: ${counts.ok} acquire/release cycles, ${counts.timeouts} timeouts, ${counts.errors} other errors`);
  console.log(`stress: at rest: size=${s.size} idle=${s.idle} inUse=${s.inUse} waiting=${s.waiting}`);
  const problems: string[] = [];
  if (s.inUse || s.waiting) problems.push(`nothing is running, yet inUse=${s.inUse} and waiting=${s.waiting}`);
  if (s.size !== s.idle + s.inUse) {
    const missing = s.size - s.idle - s.inUse;
    problems.push(
      `size=${s.size} but idle + inUse = ${s.idle + s.inUse}: ${missing} connection(s) are owned by the pool ` +
        "and reachable by nobody. That capacity is lost for good.",
    );
  }
  if (db.openConnections !== s.size) problems.push(`the database has ${db.openConnections} open connections but the pool counts ${s.size}`);
  if (s.size > MAX_SIZE) problems.push(`size=${s.size} is above maxSize=${MAX_SIZE}`);
  await pool.close();
  if (problems.length) {
    for (const p of problems) console.log(`stress: INVARIANT BROKEN: ${p}`);
    console.log(`stress: reproduce with STRESS_SEED=${SEED} (timing still varies run to run)`);
    return 1;
  }
  console.log("stress: no invariant broken in this run. That is not a proof: try again, or longer.");
  return 0;
}

process.exitCode = await main();
