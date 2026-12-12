/** @type {import('next').NextConfig} */
const nextConfig = {
  ...(process.env.V2_EXPORT === "1" ? { output: "export" } : {}),
  reactStrictMode: true,
  swcMinify: true,
  distDir: process.env.NEXT_DIST_DIR || ".next",
};

module.exports = nextConfig;
