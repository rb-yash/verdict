import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { resolve } from "path";
import { copyManifest } from "./scripts/copy-manifest";

// root is "src/" so HTML entry points output as dist/sidepanel/index.html
// and dist/popup/index.html (not dist/src/sidepanel/...)
const srcDir = resolve(__dirname, "src");

export default defineConfig({
  root: srcDir,
  publicDir: resolve(__dirname, "public"),
  plugins: [react(), copyManifest()],
  build: {
    target: "esnext",
    modulePreload: false, // MV3 service workers cannot use modulepreload
    emptyOutDir: true,
    outDir: resolve(__dirname, "dist"),
    rollupOptions: {
      input: {
        background: resolve(srcDir, "background/index.ts"),
        content: resolve(srcDir, "content/index.ts"),
        sidepanel: resolve(srcDir, "sidepanel/index.html"),
        popup: resolve(srcDir, "popup/index.html"),
        options: resolve(srcDir, "options/index.html"),
      },
      output: {
        entryFileNames: (chunkInfo) => {
          // background and content must be flat filenames (no hash) —
          // manifest references them by exact name
          if (["background", "content"].includes(chunkInfo.name)) {
            return "[name].js";
          }
          return "[name]/[name].js";
        },
        chunkFileNames: "chunks/[name]-[hash].js",
        assetFileNames: "assets/[name]-[hash][extname]",
      },
    },
  },
  resolve: {
    alias: {
      "@": srcDir,
    },
  },
});
