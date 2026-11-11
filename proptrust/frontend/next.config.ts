import type { NextConfig } from "next";

const config: NextConfig = {
  reactStrictMode: true,
  distDir: process.env.PROPTRUST_E2E === "true" ? ".next-e2e" : ".next",
  poweredByHeader: false,
  turbopack: { root: process.cwd() },
  outputFileTracingRoot: process.cwd(),
};

export default config;
