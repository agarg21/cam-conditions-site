// node --test tests/gsc_low_ctr.test.mjs  (no network): low-CTR pages and their query families, totals only.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { lowCtrPages, NAME_ONLY, LOW_CTR, validatePublicSnapshot, renderMarkdown } from "../tools/gsc-snapshot.mjs";

const B = "https://conditionsnow.com/passes/bozeman-pass/";
const C = "https://conditionsnow.com/passes/canyon-creek-pass/";
const H = "https://conditionsnow.com/roads/highway-50/";
const pages = [
  { url: B, clicks: 13, impressions: 1496, ctr_percent: 0.87, average_position: 9.11 },
  { url: C, clicks: 41, impressions: 403, ctr_percent: 10.17, average_position: 5.57 },
  { url: H, clicks: 5, impressions: 920, ctr_percent: 0.54, average_position: 16.55 },
  { url: "https://conditionsnow.com/passes/x/", clicks: 0, impressions: 120, ctr_percent: 0, average_position: 5 },
];
const rows = [
  { keys: ["bozeman pass", B], clicks: 1, impressions: 600, position: 8 },
  { keys: ["bozeman pass road conditions", B], clicks: 6, impressions: 300, position: 10 },
  { keys: ["bozeman pass webcam", B], clicks: 4, impressions: 200, position: 7 },
  { keys: ["i-90 bozeman", B], clicks: 0, impressions: 100, position: 12 },
  { keys: ["canyon creek pass", C], clicks: 30, impressions: 300, position: 5 },
];

test("only pages near page one with low CTR, most impressions first", () => {
  const low = lowCtrPages(pages, rows);
  assert.deepEqual(low.map((p) => p.url), [B]);
  assert.equal(lowCtrPages(pages, rows, { ...LOW_CTR, maxPosition: 20 }).length, 2);
});

test("families: totals, weighted position, name-only bucket; families overlap", () => {
  const [b] = lowCtrPages(pages, rows);
  assert.equal(b.impressions_in_query_rows, 1200);
  const fam = Object.fromEntries(b.families.map((f) => [f.family, f]));
  assert.equal(fam[NAME_ONLY].impressions, 700); // 'bozeman pass' + 'i-90 bozeman'
  assert.equal(fam[NAME_ONLY].clicks, 1);
  assert.equal(fam["road conditions / report"].impressions, 300);
  assert.equal(fam["webcam / camera"].ctr_percent, 2);
  assert.equal(fam["pass / summit / hill (any)"].impressions, 1100);
  assert.equal(fam["pass / summit / hill (any)"].average_position, 8.4); // (600*8+300*10+200*7)/1100 = 8.36
  assert.equal(fam["interstate or highway number"].impressions, 100);
  assert.ok(!("chains / traction" in fam)); // empty families left out
  assert.equal(b.families[0].family, "pass / summit / hill (any)");
});

test("public snapshot keeps no query text; markdown lists the page", () => {
  const snap = { schema_version: 1, site: "conditions-now", property: "sc-domain:conditionsnow.com", visibility: "public-summary",
    collection_mode: "x", collected_at: "2026-12-26T17:00:00Z", data_through: "2026-12-24",
    gsc: { priority_inspection: { indexing_requested: false, urls: [], unknown_urls: [], inspected: 0, indexed: 0, unknown: 0 },
      performance: { page_rows: pages.slice(0, 1) }, low_ctr_pages: { note: "n", pages: lowCtrPages(pages, rows) } } };
  const allowed = new Set([B]);
  assert.equal(validatePublicSnapshot(snap, allowed), true);
  assert.ok(!JSON.stringify(snap.gsc.low_ctr_pages).includes("bozeman pass road"));
  const leaky = structuredClone(snap);
  leaky.gsc.low_ctr_pages.pages[0].families[0].query = "bozeman pass";
  assert.throws(() => validatePublicSnapshot(leaky, allowed), /query text/);
  const renamed = structuredClone(snap);
  renamed.gsc.low_ctr_pages.pages[0].families[0].family = "bozeman pass";
  assert.throws(() => validatePublicSnapshot(renamed, allowed), /query text/);
  assert.throws(() => validatePublicSnapshot(snap, new Set(["https://conditionsnow.com/"])), /allowlist/);
  const real = JSON.parse(readFileSync(new URL("../ops/gsc-snapshots/2026-12-25.json", import.meta.url), "utf8"));
  real.gsc.low_ctr_pages = { note: "n", pages: lowCtrPages(pages, rows) };
  const md = renderMarkdown(real);
  assert.match(md, /## Low-CTR pages, 28 days/);
  assert.match(md, /bozeman-pass\/: 1496 impressions, 0.87% CTR, position 9.11; 1200 impressions in query rows/);
  assert.match(md, /\| no intent word \(place or road name only\) \| 1 \| 700 \| 0.14% \| 8.6 \|/);
});
