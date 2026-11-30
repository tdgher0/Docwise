import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "export",
  // GitHub Pages serves this project from /Docwise/, while local development
  // uses the domain root.
  basePath: process.env.GITHUB_PAGES === "true" ? "/Docwise" : "",
  trailingSlash: true,
  poweredByHeader: false,
};

export default nextConfig;

