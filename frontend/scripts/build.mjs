import { spawnSync } from "node:child_process";
import { resolve } from "node:path";

const steps = [
  [resolve("node_modules/typescript/bin/tsc"), ["--noEmit"]],
  [resolve("node_modules/vite/bin/vite.js"), ["build"]],
];

for (const [script, args] of steps) {
  const result = spawnSync(process.execPath, [script, ...args], { stdio: "inherit" });
  if (result.error) {
    console.error(result.error.message);
    process.exit(1);
  }
  if (result.status !== 0) process.exit(result.status ?? 1);
}
