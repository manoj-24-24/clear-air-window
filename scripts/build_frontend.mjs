// Copy the static frontend to dist/ for AWS Amplify Hosting.
// No dependencies, so `npm install` and `npm run build` both work with no packages.
import { cpSync, rmSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const src = join(root, "frontend");
const out = join(root, "dist");

if (!existsSync(src)) {
  console.error("frontend/ folder not found");
  process.exit(1);
}

rmSync(out, { recursive: true, force: true });
cpSync(src, out, { recursive: true });
console.log("Copied frontend/ to dist/");
