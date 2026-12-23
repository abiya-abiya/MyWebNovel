import type { NextConfig } from "next";
import createNextIntlPlugin from "next-intl/plugin";

const apiUrl = process.env.API_URL ?? "http://127.0.0.1:8000/api/v1";

const nextConfig: NextConfig = {
  poweredByHeader: false,
  // Both lines stop Next.js from adding its own AGENTS.md file to the project.
  agentRules: false,
  experimental: { agentUpgrade: false },
  // The browser asks the website for /api/v1/..., and the website passes it to Django.
  // One address for both means the login cookie works without extra rules.
  rewrites: async () => [
    { source: "/api/v1/:path*", destination: `${apiUrl}/:path*` },
    // Covers and profile pictures. In production the web server must send them, see docs/04.
    { source: "/media/:path*", destination: `${new URL(apiUrl).origin}/media/:path*` },
  ],
  // Development only: lets you open the site from your phone in the same Wi-Fi.
  allowedDevOrigins: ["192.168.*.*"],
};

const withNextIntl = createNextIntlPlugin("./src/i18n/request.ts");
export default withNextIntl(nextConfig);
