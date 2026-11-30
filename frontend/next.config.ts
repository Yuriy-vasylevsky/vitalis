import type { NextConfig } from "next";
const config: NextConfig = {
  poweredByHeader: false,
  devIndicators: false,
  distDir: process.env.VITALIS_TEST_BUILD === "1" ? ".next-tests" : ".next",
  allowedDevOrigins: process.env.VITALIS_LAN_HOST ? [process.env.VITALIS_LAN_HOST] : undefined,
  async rewrites() {
    return [{ source: "/api/v1/:path*", destination: "http://127.0.0.1:8000/api/v1/:path*" }];
  },
};
export default config;
