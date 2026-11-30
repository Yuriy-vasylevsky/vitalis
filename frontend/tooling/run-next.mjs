import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
process.env.NEXT_TELEMETRY_DISABLED = "1";
const cli = fileURLToPath(new URL("../node_modules/next/dist/bin/next", import.meta.url));
const child = spawn(process.execPath, [cli, ...process.argv.slice(2)], { stdio: "inherit", env: process.env });
child.on("error", () => process.exit(1));
child.on("exit", code => process.exit(code ?? 1));
process.on("SIGINT", () => child.kill("SIGINT"));
process.on("SIGTERM", () => child.kill("SIGTERM"));
