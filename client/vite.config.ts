import fs from "fs";
import react from "@vitejs/plugin-react-swc";
import path from "path";
import { defineConfig } from "vite";

const repoRoot = path.resolve(__dirname, "..");

/** Local dev: ../common. Docker dev: bind-mount at client/common so Vite watches it. */
function resolveCommonRoot(): string {
  const inClient = path.resolve(__dirname, "common");
  if (fs.existsSync(inClient)) {
    return inClient;
  }
  return path.resolve(repoRoot, "common");
}

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      "@": path.resolve(__dirname, "./src"),
      "@common": resolveCommonRoot(),
    },
  },
  server: {
    fs: {
      allow: [repoRoot],
    },
  },
});
