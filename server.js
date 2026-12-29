import express from "express";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const app = express();
const PORT = Number(process.env.PORT) || 3000;
const HOST = "0.0.0.0";

app.disable("x-powered-by");

app.get("/api/health", (_req, res) => {
  res.json({ status: "ok" });
});

app.use(
  "/data",
  express.static(path.join(__dirname, "data"), {
    dotfiles: "ignore",
    fallthrough: false,
    maxAge: 0,
  }),
);

const pinsDir = path.join(__dirname, "Pins");
const pinsStatic = express.static(pinsDir, {
  dotfiles: "ignore",
  fallthrough: false,
  maxAge: "1h",
});
app.use("/Pins", pinsStatic);
app.use("/pins", pinsStatic);

const htmlPages = new Map([
  ["/", "index.html"],
  ["/index.html", "index.html"],
  ["/map", "map.html"],
  ["/map.html", "map.html"],
  ["/privacy", "privacy.html"],
  ["/privacy.html", "privacy.html"],
]);

for (const [route, filename] of htmlPages.entries()) {
  app.get(route, (_req, res) => {
    res.sendFile(path.join(__dirname, filename));
  });
}

app.use((req, res) => {
  if (req.method === "GET" && !path.extname(req.path) && !req.path.startsWith("/api/")) {
    return res.sendFile(path.join(__dirname, "index.html"));
  }
  return res.status(404).json({ error: "Not found" });
});

app.use((err, _req, res, _next) => {
  if (err && (err.status === 404 || err.statusCode === 404 || err.code === "ENOENT")) {
    return res.status(404).json({ error: "Not found" });
  }
  console.error(err);
  return res.status(500).json({ error: "Internal server error" });
});

app.listen(PORT, HOST, () => {
  console.log(`Attic Radar running at http://${HOST}:${PORT}`);
});
