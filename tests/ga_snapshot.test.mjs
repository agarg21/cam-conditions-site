// node --test tests/ga_snapshot.test.mjs  (no network): GA snapshot windows, custom names, public-safety filters.
import test from "node:test";
import assert from "node:assert/strict";
import { windows, customNames, rows, pageRows, validate, markdown, PROPERTY, pageKind, kindRows, shortSessions, scaledShort, sectionTotals, SECTION_CAP_S, histograms, BUCKETS, inAppRows, IN_APPS, SOURCES, sourceName, sourceRows } from "../tools/ga-snapshot.mjs";
import { readFileSync } from "node:fs";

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
  assert.deepEqual(missing, ["dimension link_domain", "dimension time_bucket", "dimension in_app"]);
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
  // GA counts 9 sessions, Direct 5: 4 of 9 row sessions short -> about 4 automated, 5 real; Direct 4/5 rows -> 1 real, 4 automated.
  assert.match(md, /Of 9 sessions: about 5 real people \(56%\), about 4 likely automated \(44%, under 2 s engaged\)/);
  assert.match(md, /Direct 1\/4/);
  assert.match(md, /land on (road 2, home 2|home 2, road 2)/);
  assert.match(md, /Page kinds from the path .*home 1\/1\/0\/0/);
});

test("real + likely automated add up to GA's own total, per channel too (owner 2026-12-24)", () => {
  const ss = { sessions: 172, short: 74, channels: [{ channel: "Direct", sessions: 92, short: 48 }, { channel: "AI Assistant", sessions: 45, short: 17 },
    { channel: "Organic Search", sessions: 25, short: 7 }, { channel: "Unassigned", sessions: 10, short: 2 }] };
  const sc = scaledShort(ss, 155, [{ sessionDefaultChannelGroup: "Direct", sessions: 88 }, { sessionDefaultChannelGroup: "AI Assistant", sessions: 41 },
    { sessionDefaultChannelGroup: "Organic Search", sessions: 25 }, { sessionDefaultChannelGroup: "Unassigned", sessions: 10 }]);
  assert.equal(sc.real + sc.automated, 155);
  assert.equal(sc.automated, 67);
  for (const c of sc.channels) assert.equal(c.real + c.automated, c.sessions);
  assert.deepEqual(sc.channels.find((c) => c.channel === "Direct"), { channel: "Direct", sessions: 88, automated: 46, real: 42 });
  assert.deepEqual(scaledShort({ sessions: 0, short: 0, channels: [] }, 0), { total: 0, automated: 0, real: 0, channels: [] });
});

test("section seconds capped at 600 per event; reach per 100 views of the page kind", () => {
  const names = { page_type: "customEvent:page_type", section: "customEvent:section", seconds: "customEvent:seconds" };
  const r = (pt, sec, n, s) => ({ "customEvent:page_type": pt, "customEvent:section": sec, eventCount: n, "customEvent:seconds": s });
  const t = sectionTotals([r("state", "board", 1, 7858), r("state", "board", 2, 40), r("pass", "status", 3, 30), r("pass", "status", 1, 9)],
    names, { state: 20, pass: 8 });
  const b = t.find((x) => x.section === "board");
  assert.deepEqual([b.events, b.seconds_raw, b.seconds, b.rows_over_cap, b.avg_s, b.reach_pct], [3, 7898, SECTION_CAP_S + 40, 1, 213, 15]);
  const st = t.find((x) => x.section === "status");
  assert.deepEqual([st.events, st.seconds, st.avg_s, st.reach_pct], [4, 39, 10, 50]);
  assert.equal(t[0].section, "board");
  const md = markdown({ collected_at: "2026-12-25T10:41:00Z", property: PROPERTY, custom: { page_type: "customEvent:page_type", link_domain: "customEvent:link_domain" }, custom_missing: [],
    windows: { yesterday: { start: "2026-12-24", end: "2026-12-24", totals: { sessions: 1, screenPageViews: 1, engagedSessions: 1, userEngagementDuration: 1, activeUsers: 1 },
      channels: [], pages: [], sections: t, camera_source: [{ "customEvent:page_type": "pass", "customEvent:link_domain": "cwwp2.dot.ca.gov", eventCount: 4 }] } } });
  assert.match(md, /state\/board 15%, 213 s, 640 s; pass\/status 50%, 10 s, 39 s\./);
  assert.match(md, /capped at 600 s, 1 capped/);
  assert.match(md, /pass to cwwp2\.dot\.ca\.gov 4/);
  const snap = { visibility: "public-summary", property: PROPERTY, windows: { y: { sections: t, camera_source: [{ link_domain: "cwwp2.dot.ca.gov" }] } } };
  assert.ok(validate(snap, new Set()));
  assert.throws(() => validate({ ...snap, windows: { y: { camera_source: [{ link_domain: "a b" }] } } }, new Set()));
});

test("time-bucket histograms per page kind and section; events without a bucket are left out", () => {
  const r = (pt, tb, n) => ({ pt, tb, eventCount: n });
  const h = histograms([r("pass", "2-5", 3), r("pass", "40-90", 1), r("road", "0-2", 2), r("pass", "(not set)", 9)], (x) => x.pt, (x) => x.tb);
  assert.deepEqual(h, [{ key: "pass", n: 4, buckets: { "2-5": 3, "40-90": 1 } }, { key: "road", n: 2, buckets: { "0-2": 2 } }]);
  const md = markdown({ collected_at: "2026-12-26T10:41:00Z", property: PROPERTY, custom: {}, custom_missing: [],
    windows: { yesterday: { start: "2026-12-25", end: "2026-12-25", totals: { sessions: 1, screenPageViews: 1, engagedSessions: 1, userEngagementDuration: 1, activeUsers: 1 },
      channels: [], pages: [], page_time: h, section_buckets: [{ key: "pass/status", n: 2, buckets: { "600+": 2 } }] } } });
  assert.match(md, /- pass \(4\): 2-5 s 75%, 40-90 s 25%/);
  assert.match(md, /- pass\/status \(2\): 600\+ s 100%/);
  const snap = { visibility: "public-summary", property: PROPERTY, windows: { y: { page_time: h } } };
  assert.ok(validate(snap, new Set()));
  assert.throws(() => validate({ ...snap, windows: { y: { page_time: [{ key: "pass", n: 1, buckets: { "7-8": 1 } }] } } }, new Set()));
  assert.ok(BUCKETS.includes("180-600"));
});

test("in-app browsers: Direct by app, unknown names summed, names match the tag in build_site.py (owner 2026-12-26)", () => {
  const r = (ch, app, n, e) => ({ sessionDefaultChannelGroup: ch, "customEvent:in_app": app, sessions: n, engagedSessions: e, eventCount: n });
  const rowsIn = [r("Direct", "facebook", 5, 3), r("Direct", "none", 9, 2), r("Direct", "(not set)", 40, 20), r("Organic Search", "none", 7, 6),
    r("Direct", "Mozilla/5.0 (iPhone)", 1, 0), r("Direct", "tiktok", 1, 1)];
  const list = inAppRows(rowsIn, "customEvent:in_app");
  assert.deepEqual(list.find((x) => x.channel === "Direct" && x.in_app === "(other)"), { channel: "Direct", in_app: "(other)", sessions: 2, engagedSessions: 1, views: 2 });
  assert.ok(!list.some((x) => /Mozilla|tiktok/.test(x.in_app)));
  const md = markdown({ collected_at: "2026-12-27T10:41:00Z", property: PROPERTY, custom: {}, custom_missing: [],
    windows: { yesterday: { start: "2026-12-26", end: "2026-12-26", totals: { sessions: 62, screenPageViews: 62, engagedSessions: 32, userEngagementDuration: 1, activeUsers: 1 },
      channels: [], pages: [], in_app: list } } });
  assert.match(md, /Direct: \(not set\) 40 \(20 engaged\), none 9 \(2 engaged\), facebook 5 \(3 engaged\), \(other\) 2 \(1 engaged\)\./);
  assert.match(md, /All channels: \(not set\) 40 \(20 engaged\), none 16 \(8 engaged\)/);
  const snap = { visibility: "public-summary", property: PROPERTY, windows: { y: { in_app: list } } };
  assert.ok(validate(snap, new Set()));
  assert.throws(() => validate({ ...snap, windows: { y: { in_app: [{ channel: "Direct", in_app: "Mozilla/5.0" }] } } }, new Set()));
  const py = readFileSync(new URL("../scripts/build_site.py", import.meta.url), "utf8");
  const names = [...py.match(/IN_APPS = \(([\s\S]*?)\)\n\n/)[1].matchAll(/\("([a-z_]+)", "/g)].map((m) => m[1]);
  assert.deepEqual([...names, "none"], IN_APPS);
});

test("sessions by source: search engines and assistants from a fixed list, every other referrer 'other' (Q50)", () => {
  const want = { google: "google", "google.com": "google", "www.google.co.uk": "google", "news.google.com": "other",
    bing: "bing", "cn.bing.com": "bing", "edgeservices.bing.com": "other", yahoo: "yahoo", "search.yahoo.com": "yahoo",
    "us.search.yahoo.com": "yahoo", "mail.yahoo.com": "other", duckduckgo: "duckduckgo", "ecosia.org": "ecosia",
    "chatgpt.com": "chatgpt.com", "chat.openai.com": "chatgpt.com", perplexity: "perplexity.ai", "www.perplexity.ai": "perplexity.ai",
    "gemini.google.com": "gemini", "copilot.microsoft.com": "copilot", "copilot.com": "copilot", "meta.ai": "meta.ai",
    "(direct)": "direct", "(not set)": "(not set)", "": "(not set)", "l.facebook.com": "other", "reddit.com": "other",
    "someone.example/path?email=a@b.c": "other", "googlegroups.com": "other", "notbing.com": "other",
    "r.search.yahoo.com": "yahoo", "uk.yahoo.com": "other", "html.duckduckgo.com": "duckduckgo", "lite.duckduckgo.com": "duckduckgo",
    "com.google.android.googlequicksearchbox": "google", "google.com.au": "google", "google.xyz": "other", "google.com.xyz": "other" };
  for (const [raw, name] of Object.entries(want)) assert.equal(sourceName(raw), name, raw);
  const rep = { dimensionHeaders: [{ name: "sessionSource" }], metricHeaders: [{ name: "sessions" }, { name: "engagedSessions" }],
    rows: [["google", 30, 20], ["bing", 9, 7], ["cn.bing.com", 1, 1], ["(direct)", 40, 10], ["l.facebook.com", 3, 1], ["reddit.com", 2, 2], ["chatgpt.com", 12, 9]]
      .map(([s, n, e]) => ({ dimensionValues: [{ value: s }], metricValues: [{ value: String(n) }, { value: String(e) }] })) };
  const src = sourceRows(rows(rep));
  assert.deepEqual(src.map((r) => [r.source, r.kind, r.sessions, r.engagedSessions]),
    [["direct", "direct", 40, 10], ["google", "search", 30, 20], ["chatgpt.com", "assistant", 12, 9], ["bing", "search", 10, 8], ["other", "other", 5, 3]]);
  assert.equal(src.reduce((t, r) => t + r.sessions, 0), 97); // sums to GA's rows, nothing dropped
  assert.ok(!JSON.stringify(src).includes("facebook") && !JSON.stringify(src).includes("reddit"));
  for (const r of src) assert.equal(SOURCES[r.source], r.kind);
  const snap = { visibility: "public-summary", property: PROPERTY, windows: { to_date: { sources: src } } };
  assert.ok(validate(snap, new Set()));
  assert.throws(() => validate({ ...snap, windows: { to_date: { sources: [{ source: "reddit.com", kind: "other", sessions: 1, engagedSessions: 0 }] } } }, new Set()), /source/);
  assert.throws(() => validate({ ...snap, windows: { to_date: { sources: [{ source: "bing", kind: "assistant", sessions: 1, engagedSessions: 0 }] } } }, new Set()), /source/);
  assert.throws(() => validate({ ...snap, windows: { to_date: { sources: [{ source: "other", kind: "other", raw: "reddit.com", sessions: 1, engagedSessions: 0 }] } } }, new Set()), /field/);
  assert.throws(() => validate({ ...snap, windows: { to_date: { sources: [{ source: "bing", kind: "search", sessions: "9", engagedSessions: 0 }] } } }, new Set()), /sessions/);
  const md = markdown({ collected_at: "2027-01-02T10:41:00Z", property: PROPERTY, custom: {}, custom_missing: [],
    windows: { yesterday: { start: "2027-01-01", end: "2027-01-01", totals: { sessions: 97 }, sources: src }, to_date: { start: "2026-12-22", end: "2027-01-02", totals: {}, sources_skipped: "GA refused the query (400)" } } });
  assert.match(md, /Sessions by source \(engaged; .*\): direct 40 \(10\), google 30 \(20\), chatgpt\.com 12 \(9\), bing 10 \(8\), other 5 \(3\)\./);
  assert.match(md, /Sessions by source: not measured \(GA refused the query \(400\)\)\./);
});
