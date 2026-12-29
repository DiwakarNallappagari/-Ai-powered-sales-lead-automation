import { spawnSync } from "node:child_process";
import { resolve } from "node:path";

const vite = resolve("node_modules/vite/bin/vite.js");
const result = spawnSync(process.execPath, [vite, ...process.argv.slice(2)], {
  stdio: "inherit",
});

if (result.error) {
  console.error(result.error.message);
  process.exit(1);
}

process.exit(result.status ?? 1);
