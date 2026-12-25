import {
  accessSync,
  constants,
  copyFileSync,
  mkdirSync,
  statSync,
} from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const currentDir: string = dirname(fileURLToPath(import.meta.url));
const sourcePath: string = join(currentDir, "POST.json");
const outputDir: string = "/output";
const destinationPath: string = join(outputDir, "POST.json");

function fail(message: string, err?: unknown): never {
  const detail: string = err instanceof Error ? ` (${err.message})` : "";
  console.error(`Error: ${message}${detail}`);
  process.exit(1);
}

// 1. Validate source POST.json exists, is a regular file, and is readable
try {
  const srcStat = statSync(sourcePath);
  if (!srcStat.isFile()) {
    fail(`Expected a regular file at ${sourcePath}, but found a non-file entry.`);
  }
  accessSync(sourcePath, constants.R_OK);
} catch (err: unknown) {
  fail(`Missing or unreadable source file ${sourcePath}.`, err);
}

// 2. Ensure /output exists and is a writable directory (safe on pre-mounted / read-only rootfs)
let outputExists: boolean = false;
try {
  const outStat = statSync(outputDir);
  if (!outStat.isDirectory()) {
    fail(`Output path ${outputDir} already exists but is not a directory.`);
  }
  outputExists = true;
} catch (err: unknown) {
  const code: string | undefined =
    err && typeof err === "object" && "code" in err
      ? String((err as { code?: unknown }).code)
      : undefined;
  if (code !== "ENOENT") {
    fail(`Cannot inspect output directory ${outputDir}.`, err);
  }
}

if (!outputExists) {
  try {
    mkdirSync(outputDir, { recursive: true });
  } catch (err: unknown) {
    fail(`Failed to create output directory ${outputDir}.`, err);
  }
}

try {
  accessSync(outputDir, constants.W_OK);
} catch (err: unknown) {
  fail(`Output directory ${outputDir} is not writable.`, err);
}

// 3. Copy POST.json unless source and destination already resolve to the same path
try {
  if (resolve(sourcePath) !== resolve(destinationPath)) {
    copyFileSync(sourcePath, destinationPath);
  }
} catch (err: unknown) {
  fail(`Failed to copy ${sourcePath} to ${destinationPath}.`, err);
}

console.log(`Copied ${sourcePath} to ${destinationPath}`);
