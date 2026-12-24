// node --test tests/ga_snapshot.test.mjs  (no network): GA snapshot windows, custom names, public-safety filters.
import test from "node:test";
import assert from "node:assert/strict";
import { windows, customNames, rows, pageRows, validate, markdown, PROPERTY, pageKind, kindRows, shortSessions } from "../tools/ga-snapshot.mjs";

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

test("page kind comes from the path (page_view never carries page_type)", () => {
  assert.equal(pageKind("/"), "home");
  assert.equal(pageKind("/passes/snoqualmie-pass/"), "pass");
  assert.equal(pageKind("/roads/i-82-washington/"), "road");
  assert.equal(pageKind("/states/iowa/"), "state");
  assert.equal(pageKind("/states/california/cameras/"), "state_cameras");
  assert.equal(pageKind("/sources/"), "sources");
  assert.equal(pageKind("/passes/x/?utm=1"), "pass");
  assert.equal(pageKind("/secret/a/b"), "other");
  assert.equal(pageKind(""), "other");
  const k = kindRows([{ pagePath: "/passes/a/", screenPageViews: 4, sessions: 3, engagedSessions: 2, userEngagementDuration: 80 },
    { pagePath: "/passes/b/", screenPageViews: 2, sessions: 2, engagedSessions: 0, userEngagementDuration: 4 },
    { pagePath: "/", screenPageViews: 1, sessions: 1, engagedSessions: 1, userEngagementDuration: 30 }]);
  assert.deepEqual(k.map((r) => [r.kind, r.screenPageViews, r.sessions, r.avg_engagement_s_per_view]), [["pass", 6, 5, 14], ["home", 1, 1, 30]]);
});

test("short sessions: under 2 s engaged per session, per channel, landing kind; totals only", () => {
  const r = (ch, lp, n, eng, sec) => ({ sessionDefaultChannelGroup: ch, landingPage: lp, sessions: n, engagedSessions: eng, userEngagementDuration: sec });
  const s = shortSessions([r("Direct", "/roads/i-82-washington/", 1, 0, 0), r("Direct", "/roads/i-82-washington/", 1, 0, 1),
    r("Direct", "/passes/a/", 1, 1, 40), r("Direct", "/", 2, 0, 3), r("Organic Search", "/passes/a/", 1, 1, 30),
    r("AI Assistant", "/passes/b/", 3, 1, 7)]);
  assert.equal(s.sessions, 9);
  assert.equal(s.short, 4);
  assert.equal(s.sessions_in_single_rows, 4);
  const d = s.channels.find((c) => c.channel === "Direct");
  assert.deepEqual([d.sessions, d.engagedSessions, d.short], [5, 1, 4]);
  assert.deepEqual(d.short_by_landing_kind, { road: 2, home: 2 });
  assert.equal(s.channels.find((c) => c.channel === "AI Assistant").short, 0); // 7 s over 3 sessions = 2.3 s each
  assert.ok(!JSON.stringify(s).includes("i-82"));
  const snap = { visibility: "public-summary", property: PROPERTY, windows: { yesterday: { short_sessions: s } } };
  assert.ok(validate(snap, new Set()));
  assert.throws(() => validate({ ...snap, windows: { y: { short_sessions: { channels: [{ channel: "a@b.c" }] } } } }, new Set()));
  const md = markdown({ collected_at: "2026-12-25T10:41:00Z", property: PROPERTY, custom: {}, custom_missing: [],
    windows: { yesterday: { start: "2026-12-24", end: "2026-12-24", totals: { sessions: 9, screenPageViews: 9, engagedSessions: 3, userEngagementDuration: 81, activeUsers: 8 },
      channels: [{ sessionDefaultChannelGroup: "Direct", sessions: 5, engagedSessions: 1 }], page_kinds: kindRows([{ pagePath: "/", screenPageViews: 1, sessions: 1, engagedSessions: 0, userEngagementDuration: 0 }]),
      short_sessions: s, pages: [] } } });
  assert.match(md, /Direct 5 \(1 engaged\)/);
  assert.match(md, /Under 2 s engaged .*4 of 9 sessions; Direct 4 of 5 \(landing on (road 2, home 2|home 2, road 2)\)/);
  assert.match(md, /Real people, roughly: 5 sessions/);
  assert.match(md, /Page kinds from the path .*home 1\/1\/0\/0/);
});
