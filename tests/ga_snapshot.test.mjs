// node --test tests/ga_snapshot.test.mjs  (no network): GA snapshot windows, custom names, public-safety filters.
import test from "node:test";
import assert from "node:assert/strict";
import { windows, customNames, rows, pageRows, validate, markdown, PROPERTY } from "../tools/ga-snapshot.mjs";

test("first day has no 'yesterday'; later days do; window starts at the tag date, at most 28 days", () => {
  assert.deepEqual(windows(new Date("2026-12-22T22:00:00Z")).map((w) => w.name), ["to_date"]);
  const w = windows(new Date("2026-12-24T10:00:00Z"));
  assert.deepEqual(w, [{ name: "yesterday", startDate: "2026-12-23", endDate: "2026-12-23" },
    { name: "to_date", startDate: "2026-12-22", endDate: "2026-12-24" }]);
  assert.equal(windows(new Date("2027-03-01T00:00:00Z")).at(-1).startDate, "2027-02-02");
});

test("custom definitions: found by parameter, missing ones named", () => {
  const meta = { dimensions: [{ apiName: "customEvent:section" }, { apiName: "customEvent:page_type" }], metrics: [{ apiName: "customEvent:seconds" }] };
  const { found, missing } = customNames(meta);
  assert.equal(found.section, "customEvent:section");
  assert.equal(found.seconds, "customEvent:seconds");
  assert.deepEqual(missing, ["dimension link_domain"]);
});

test("rows() maps headers; pages outside the sitemap are summed, never listed", () => {
  const rep = { dimensionHeaders: [{ name: "pagePath" }], metricHeaders: [{ name: "sessions" }, { name: "screenPageViews" }, { name: "engagedSessions" }, { name: "userEngagementDuration" }],
    rows: [{ dimensionValues: [{ value: "/passes/snoqualmie-pass/" }], metricValues: [{ value: "3" }, { value: "4" }, { value: "2" }, { value: "80" }] },
      { dimensionValues: [{ value: "/secret?email=a@b.c" }], metricValues: [{ value: "1" }, { value: "1" }, { value: "0" }, { value: "5" }] }] };
  const p = pageRows(rows(rep), new Set(["/passes/snoqualmie-pass/"]));
  assert.equal(p.length, 2);
  assert.equal(p[0].avg_engagement_s_per_view, 20);
  assert.equal(p[1].pagePath, "(other paths, summed)");
  assert.equal(p[1].paths, 1);
  assert.ok(!JSON.stringify(p).includes("email"));
});

test("validate() refuses ids, stray paths and odd domains", () => {
  const ok = { visibility: "public-summary", property: PROPERTY, windows: { to_date: { pages: [{ pagePath: "/" }], outbound: [{ link_domain: "wsdot.com" }] } } };
  assert.ok(validate(ok, new Set(["/"])));
  assert.throws(() => validate({ ...ok, clientId: "1" }, new Set(["/"])));
  assert.throws(() => validate(ok, new Set(["/x/"])));
  assert.throws(() => validate({ ...ok, windows: { to_date: { outbound: [{ link_domain: "a b" }] } } }, new Set(["/"])));
});

test("markdown renders a day with no custom data", () => {
  const md = markdown({ collected_at: "2026-12-22T22:30:00Z", property: PROPERTY, custom: {}, custom_missing: ["metric seconds"],
    windows: { to_date: { start: "2026-12-22", end: "2026-12-22", totals: { sessions: 0, screenPageViews: 0, engagedSessions: 0, userEngagementDuration: 0, activeUsers: 0 }, channels: [], pages: [] } } });
  assert.match(md, /not found in GA.*metric seconds/);
  assert.match(md, /0 sessions/);
});
