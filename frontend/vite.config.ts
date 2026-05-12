import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  envDir: "..",
  server: {
    host: "0.0.0.0",
    port: 8010,
    strictPort: true,
    allowedHosts: ["start.main2.softline.co.kr", "main2.softline.co.kr"],
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8009",
        changeOrigin: true,
      },
    },
  },
});
