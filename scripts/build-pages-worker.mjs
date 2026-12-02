/**
 * Builds the Cloudflare Pages Advanced Mode `_worker.js` bundle directly from
 * `worker/src/index.ts` (zero code duplication with the standalone Worker)
 * and writes `_routes.json` so static assets bypass Functions invocations while
 * the 5 API routes execute on Cloudflare Pages Functions + Workers AI.
 */

import fs from "node:fs";
import path from "node:path";
import zlib from "node:zlib";
import { build } from "esbuild";

const ROOT_DIR = path.resolve(import.meta.dirname, "..");
const ENTRY_FILE = path.join(ROOT_DIR, "worker", "src", "index.ts");
const DIST_DIR = path.join(ROOT_DIR, "frontend", "dist");
const OUT_WORKER = path.join(DIST_DIR, "_worker.js");
const OUT_ROUTES = path.join(DIST_DIR, "_routes.json");

if (!fs.existsSync(DIST_DIR)) {
  throw new Error(
    `Frontend build directory not found at ${DIST_DIR}. Run 'npm run build:frontend' first.`,
  );
}

await build({
  entryPoints: [ENTRY_FILE],
  outfile: OUT_WORKER,
  bundle: true,
  format: "esm",
  target: "es2022",
  platform: "neutral",
  mainFields: ["module", "main"],
  conditions: ["workerd", "worker", "browser", "module", "import"],
  minify: true,
  sourcemap: false,
  legalComments: "none",
});

// Route only the 5 API paths to _worker.js; serve all static React assets directly from Pages CDN
const routesConfig = {
  version: 1,
  include: ["/health", "/languages/*", "/detect", "/translate"],
  exclude: [],
};
fs.writeFileSync(OUT_ROUTES, `${JSON.stringify(routesConfig, null, 2)}\n`, "utf8");

const rawBytes = fs.readFileSync(OUT_WORKER);
const gzipBytes = zlib.gzipSync(rawBytes);
console.log(
  `Built Cloudflare Pages Advanced Mode _worker.js: ${(rawBytes.length / 1024).toFixed(2)} KiB (gzip: ${(gzipBytes.length / 1024).toFixed(2)} KiB)`,
);
console.log(`Wrote ${path.relative(ROOT_DIR, OUT_ROUTES)}`);
