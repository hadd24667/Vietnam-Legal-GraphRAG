// Keep Next's tracked legacy build completely separate from the V2 export.
import { cpSync, mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { execFileSync } from "node:child_process";
import path from "node:path";

mkdirSync(".cache", {recursive: true});
const stage = mkdtempSync(".cache/workspace-");
for (const name of ["src", "next-env.d.ts", "package.json", "next.config.js", "postcss.config.js", "tailwind.config.js", "tsconfig.json"]) {
  cpSync(name, path.join(stage, name), {recursive: true});
}
execFileSync(process.execPath, [path.resolve("node_modules/next/dist/bin/next"), "build"], {
  cwd: stage, stdio: "inherit",
  env: {...process.env, NEXT_TELEMETRY_DISABLED: "1", NEXT_DIST_DIR: ".next", V2_EXPORT: "1", NEXT_PUBLIC_API_URL: "/api"}
});
writeFileSync(".cache/workspace.txt", path.basename(stage));
