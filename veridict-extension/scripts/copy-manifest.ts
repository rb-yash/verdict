import type { Plugin } from "vite";
import { readFileSync, writeFileSync } from "fs";
import { resolve } from "path";

/**
 * Vite plugin that copies public/manifest.json to dist/manifest.json
 * after the bundle is written. Runs as a closeBundle hook so all output
 * files are already in place when the copy occurs.
 */
export function copyManifest(): Plugin {
  return {
    name: "copy-manifest",
    closeBundle() {
      const src = resolve(__dirname, "../public/manifest.json");
      const dest = resolve(__dirname, "../dist/manifest.json");
      const manifest = readFileSync(src, "utf-8");
      writeFileSync(dest, manifest, "utf-8");
    },
  };
}
