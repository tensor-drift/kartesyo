import { defineConfig } from "astro/config";
import sitemap from "@astrojs/sitemap";
import tailwindcss from "@tailwindcss/vite";

const siteUrl = (process.env.SITE_URL || "https://kartesyo.com").replace(/\/$/, "");

export default defineConfig({
  site: siteUrl,
  output: "static",
  compressHTML: true,
  trailingSlash: "always",
  build: {
    inlineStylesheets: "always",
  },
  integrations: [
    sitemap({
      changefreq: "daily",
      priority: 0.7,
      lastmod: new Date(),
    }),
  ],
  vite: {
    plugins: [tailwindcss()],
    build: {
      cssMinify: true,
    },
  },
});
