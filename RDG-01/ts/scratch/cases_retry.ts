/**
 * Your edge-case inputs for retry.ts.
 *
 * Each case is a function with no arguments (it may be async). Whatever it
 * returns is recorded; if it throws, the error name and message are recorded.
 * Add your three cases to `cases`, and give each a name you also use in the
 * Predictions table of RDG-01/READING-retry.md. Cases whose names start with
 * "example" don't count.
 *
 * fakes.ts has FlakyOp (fails on cue), FakeSleep (records delays), FakeClock,
 * and helpers to make Node-style errors.
 */
import { retry } from "../retry.ts";
import { FakeClock, FakeSleep, FlakyOp, sysError, timeoutError } from "./fakes.ts";

export const cases: Record<string, () => unknown> = {
  async exampleSucceedsSecondTime() {
    const op = new FlakyOp<string>([timeoutError("slow"), "ok"]);
    const fake = new FakeSleep();
    const result = await retry(op.call, { sleep: fake.sleep, random: () => 1 });
    return [result, op.calls, fake.delays];
  },
};
