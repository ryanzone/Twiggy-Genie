// "npm run build" makes plain files in out/ that FastAPI serves.
// "npm run dev" runs on port 3000 and passes /api calls to FastAPI on port 8000.
const production = process.env.NODE_ENV === "production";

module.exports = {
  turbopack: { root: __dirname },
  ...(production
    ? { output: "export" }
    : {
        compress: false, // so streamed replies are not held back
        rewrites: async () => [
          { source: "/api/:path*", destination: "http://127.0.0.1:8000/api/:path*" },
        ],
      }),
};
