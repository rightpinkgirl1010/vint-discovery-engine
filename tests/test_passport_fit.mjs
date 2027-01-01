import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import vm from "node:vm";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const source = fs.readFileSync(path.join(here, "..", "passport.js"), "utf8");
const sandbox = {
  window: {},
  document: { readyState: "loading", addEventListener() {} },
  localStorage: { getItem() { return null; }, setItem() {} },
  setTimeout,
  clearTimeout,
  setInterval() { return 1; },
  addEventListener() {},
  console
};
sandbox.window = sandbox;
vm.runInNewContext(source, sandbox, { filename: "passport.js" });
const fit = sandbox.ArPassport;

test("extracts explicit apparel size labels without guessing from arbitrary numbers", () => {
  assert.equal(fit.extractSize("Vintage dress, size 18W"), "18");
  assert.equal(fit.extractSize("Oversized jacket SZ 2X"), "2X");
  assert.equal(fit.extractSize("No size stated, 1990s style"), "");
});

test("normalizes plus and numeric sizes into an approximate comparison", () => {
  assert.equal(fit.sizeComparison("18W", "2X"), "Listed size is in your usual size range");
  assert.match(fit.sizeComparison("XL", "2X"), /smaller than your usual size/);
  assert.match(fit.sizeComparison("3X", "1X"), /larger than your usual size/);
});

test("does not invent a size verdict when either size is missing or unrecognized", () => {
  assert.equal(fit.sizeComparison("", "2X"), "");
  assert.equal(fit.sizeComparison("one size", "2X"), "");
});

test("routes dresses, bottoms and tops to separate size preferences", () => {
  assert.equal(fit.apparelField("Vintage maxi dress"), "dressSize");
  assert.equal(fit.apparelField("Wide-leg jeans"), "bottomSize");
  assert.equal(fit.apparelField("Leather bomber jacket"), "topSize");
});
