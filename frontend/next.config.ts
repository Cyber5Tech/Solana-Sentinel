import type { NextConfig } from "next";
import { PHASE_PRODUCTION_SERVER } from "next/constants";

import { validateFrontendSecurityConfig } from "./src/lib/server/security-core.mjs";

function createConfig(phase: string): NextConfig {
  validateFrontendSecurityConfig(process.env, {
    productionServer: phase === PHASE_PRODUCTION_SERVER,
  });

  return {
    cacheComponents: true,
    partialPrefetching: true,
    async headers() {
      return [
        {
          source: "/:path*",
          headers: [
            { key: "X-Content-Type-Options", value: "nosniff" },
            { key: "X-Frame-Options", value: "DENY" },
            { key: "Referrer-Policy", value: "no-referrer" },
            {
              key: "Permissions-Policy",
              value: "camera=(), microphone=(), geolocation=()",
            },
            {
              key: "Strict-Transport-Security",
              value: "max-age=31536000; includeSubDomains",
            },
          ],
        },
      ];
    },
    turbopack: {
      rules: {
        "*.css": {
          loaders: ["@tailwindcss/turbopack"],
          as: "*.css",
        },
      },
    },
  };
}

export default createConfig;
