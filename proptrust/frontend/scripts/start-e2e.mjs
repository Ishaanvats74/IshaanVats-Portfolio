import { spawnSync } from "node:child_process";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

process.env.PROPTRUST_E2E = "true";
process.env.NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:18000";
const cli = resolve("node_modules/next/dist/bin/next");
const build = spawnSync(process.execPath, [cli, "build", "--webpack"], { env: process.env, stdio: "inherit" });
if (build.status !== 0) process.exit(build.status || 1);
process.argv = [process.execPath, cli, "start", "--hostname", "127.0.0.1", "--port", "13001"];
await import(pathToFileURL(cli).href);
