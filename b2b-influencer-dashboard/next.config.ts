import type { NextConfig } from "next";

// Where the Next.js server forwards /api, /health and /ready. Rewrites are
// resolved at build time, so Docker passes BACKEND_INTERNAL_URL as a build arg
// (http://backend:8000 inside compose). Local dev keeps the 127.0.0.1 default.
const backend = (process.env.BACKEND_INTERNAL_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");

const nextConfig: NextConfig = {
  // The Docker image ships the self-contained server bundle only.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  transpilePackages: ["@designcodeio/threeui", "three128"],
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${backend}/api/:path*`,
      },
      {
        source: "/health",
        destination: `${backend}/health`,
      },
      {
        source: "/ready",
        destination: `${backend}/ready`,
      },
    ];
  },
};

export default nextConfig;
