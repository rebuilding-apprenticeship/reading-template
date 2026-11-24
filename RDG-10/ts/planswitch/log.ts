// Logging to stderr, so the JSON a script prints on stdout stays clean.
export const log = {
  info: (msg: string) => process.stderr.write(`INFO planswitch: ${msg}\n`),
  warn: (msg: string) => process.stderr.write(`WARNING planswitch: ${msg}\n`),
};
