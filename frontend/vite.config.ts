import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  base: "/geoestab3d/",
  plugins: [react()],
  server: {
    port: 5173,
    open: true,
  },
});
