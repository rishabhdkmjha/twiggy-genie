/** @type {import('next').NextConfig} */
export default {
  reactStrictMode: true,
  ...(process.env.TWIGGY_COMBINED === "1" && {
    env: { NEXT_PUBLIC_API_URL: "" },
    async rewrites() {
      return ["/api/:path*", "/health", "/ready", "/mcp", "/mcp/:path*", "/docs", "/openapi.json", "/redoc"]
        .map(source => ({ source, destination: `http://127.0.0.1:8000${source}` }));
    },
  }),
};
