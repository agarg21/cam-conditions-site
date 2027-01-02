// Daily read-only Google Analytics summary (owner D44, 2026-12-22): totals only, nothing per visitor.
// Same read-only service account as the Search Console snapshot (Viewer on GA4 property 571290093).
// Public repo: page paths outside the live sitemap are summed into one "other" row; no user, client or session ids.
import { createSign } from "node:crypto";
import { readdir, readFile, writeFile, mkdir } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { join, resolve } from "node:path";
import { base64url } from "./gsc-snapshot.mjs";

const rootDir = fileURLToPath(new URL("../", import.meta.url));
const outputDir = join(rootDir, "ops", "ga-snapshots");
const SITE = "https://conditionsnow.com";
export const PROPERTY = "properties/571290093";
export const GA_START = "2026-12-22"; // tag live on every page from this day (D44)
const API = "https://analyticsdata.googleapis.com/v1beta";
// Event parameters sent by the D44 tracker in scripts/build_site.py (FOOT): section, page_type, link_domain, seconds.
export const WANT_DIMS = ["section", "page_type", "link_domain", "time_bucket", "in_app"];
// in_app on page_view (owner 2026-12-26): the app whose own browser opened the page, from the user agent in the tag
// (scripts/build_site.py IN_APPS, same names), else 'none'. GA's '(not set)' = page views before that release.
export const IN_APPS = ["instagram", "facebook", "reddit", "line", "snapchat", "google_app", "whatsapp", "none"];

export function assertion(credentials, nowSeconds = Math.floor(Date.now() / 1000)) {
  const header = base64url(JSON.stringify({ alg: "RS256", typ: "JWT" }));
  const claims = base64url(JSON.stringify({ iss: credentials.client_email,
    scope: "https://www.googleapis.com/auth/analytics.readonly", aud: "https://oauth2.googleapis.com/token",
    iat: nowSeconds, exp: nowSeconds + 3600 }));
  const signer = createSign("RSA-SHA256");
  signer.update(`${header}.${claims}`);
  signer.end();
  return `${header}.${claims}.${base64url(signer.sign(credentials.private_key))}`;
}

const iso = (d) => d.toISOString().slice(0, 10);

// Two windows: yesterday (a full day; GA may still add late hits) and everything since the tag went live, at most 28 days.
export function windows(now = new Date()) {
  const today = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate()));
  const y = new Date(today); y.setUTCDate(y.getUTCDate() - 1);
  const s = new Date(today); s.setUTCDate(s.getUTCDate() - 27);
  const start = iso(s) < GA_START ? GA_START : iso(s);
  const out = [{ name: "to_date", startDate: start, endDate: iso(today) }];
  if (iso(y) >= GA_START) out.unshift({ name: "yesterday", startDate: iso(y), endDate: iso(y) });
  return out;
}

// Custom definitions as the Data API names them (customEvent:<parameter>); the 'seconds' metric is found by its parameter.
export function customNames(metadata) {
  const dims = new Set((metadata.dimensions ?? []).map((d) => d.apiName));
  const mets = (metadata.metrics ?? []).map((m) => m.apiName);
  const found = {}, missing = [];
  for (const p of WANT_DIMS) (dims.has(`customEvent:${p}`) ? (found[p] = `customEvent:${p}`) : missing.push(`dimension ${p}`));
  const sec = mets.find((m) => m === "customEvent:seconds") ?? mets.find((m) => /^customEvent:.*seconds/i.test(m));
  if (sec) found.seconds = sec; else missing.push("metric seconds");
  return { found, missing };
}

export function rows(report) {
  const dn = (report.dimensionHeaders ?? []).map((h) => h.name);
  const mn = (report.metricHeaders ?? []).map((h) => h.name);
  return (report.rows ?? []).map((r) => {
    const o = {};
    dn.forEach((n, i) => { o[n] = r.dimensionValues?.[i]?.value ?? ""; });
    mn.forEach((n, i) => { o[n] = Number(r.metricValues?.[i]?.value ?? 0); });
    return o;
  });
}

// Page rows: only paths of published pages (the sitemap); anything else is summed into one row, so the public file never holds a
// stray path or query string.
export function pageRows(list, allowedPaths) {
  const keep = [], other = { pagePath: "(other paths, summed)", sessions: 0, screenPageViews: 0, engagedSessions: 0, userEngagementDuration: 0 };
  let n = 0;
  for (const r of list) {
    if (allowedPaths.has(r.pagePath)) keep.push(r);
    else { n += 1; for (const k of Object.keys(other)) if (k !== "pagePath") other[k] += r[k] ?? 0; }
  }
  keep.sort((a, b) => b.screenPageViews - a.screenPageViews || a.pagePath.localeCompare(b.pagePath));
  if (n) keep.push({ ...other, paths: n });
  return keep.map((r) => ({ ...r, avg_engagement_s_per_view: r.screenPageViews ? Math.round(r.userEngagementDuration / r.screenPageViews) : null }));
}

// Page kind from the path (owner 2026-12-24): page_type rides only our custom events, never page_view, so GA's own page
// kind column was always blank.
export function pageKind(path) {
  const p = String(path ?? "").split(/[?#]/)[0];
  if (p === "/" || p === "/index.html") return "home";
  if (/^\/passes\/[^/]+\/?$/.test(p)) return "pass";
  if (/^\/roads\/[^/]+\/?$/.test(p)) return "road";
  if (/^\/states\/[^/]+\/cameras\/?$/.test(p)) return "state_cameras";
  if (/^\/states\/[^/]+\/?$/.test(p)) return "state";
  if (/^\/sources\/?$/.test(p)) return "sources";
  if (/^\/views\//.test(p)) return "view"; // Q53 pilots
  if (/^\/blooms\//.test(p)) return "bloom";
  if (/^\/flower-farms\//.test(p)) return "farm";
  return "other";
}

export function kindRows(list) {
  const by = new Map();
  for (const r of list) {
    const k = pageKind(r.pagePath);
    const o = by.get(k) ?? { kind: k, screenPageViews: 0, sessions: 0, engagedSessions: 0, userEngagementDuration: 0 };
    for (const m of ["screenPageViews", "sessions", "engagedSessions", "userEngagementDuration"]) o[m] += r[m] ?? 0;
    by.set(k, o);
  }
  return [...by.values()].sort((a, b) => b.screenPageViews - a.screenPageViews || a.kind.localeCompare(b.kind))
    .map((o) => ({ ...o, avg_engagement_s_per_view: o.screenPageViews ? Math.round(o.userEngagementDuration / o.screenPageViews) : null }));
}

// Sessions with under 2 s engaged ('likely automated', owner 2026-12-24). The Data API has no per-session row, so the runner asks
// for rows split by session-level dimensions (landing page, source, device, browser, OS, screen, city, new/returning) and counts a
// row's sessions as short when its engaged seconds per session are under 2. Only the per-channel totals leave the runner.
export const SHORT_S = 2;
export const SHORT_DIMS = ["sessionDefaultChannelGroup", "landingPage", "sessionSource", "deviceCategory", "browser",
  "operatingSystem", "screenResolution", "city", "newVsReturning"];
export function shortSessions(list) {
  const by = new Map();
  let single = 0, all = 0;
  for (const r of list) {
    const ch = r.sessionDefaultChannelGroup || "(not set)";
    const o = by.get(ch) ?? { channel: ch, sessions: 0, engagedSessions: 0, short: 0, short_by_landing_kind: {} };
    const n = r.sessions ?? 0;
    o.sessions += n; o.engagedSessions += r.engagedSessions ?? 0; all += n;
    if (n === 1) single += 1;
    if (n > 0 && (r.userEngagementDuration ?? 0) / n < SHORT_S) {
      o.short += n;
      const k = pageKind(r.landingPage);
      o.short_by_landing_kind[k] = (o.short_by_landing_kind[k] ?? 0) + n;
    }
    by.set(ch, o);
  }
  const channels = [...by.values()].sort((a, b) => b.sessions - a.sessions || a.channel.localeCompare(b.channel));
  return { under_s: SHORT_S, sessions: all, short: channels.reduce((t, c) => t + c.short, 0), sessions_in_single_rows: single, channels };
}

// Short-session split scaled to GA's own session totals (owner 2026-12-24: 'real' + 'likely automated' must add up to GA's total).
// The split rows over-count (a session can fall in two rows), so each channel's short share is applied to GA's sessions for it.
export function scaledShort(ss, total, channels = []) {
  const ga = new Map(channels.map((c) => [c.sessionDefaultChannelGroup, c.sessions]));
  const share = (short, rows) => (rows ? short / rows : 0);
  const auto = Math.min(total, Math.round(share(ss.short, ss.sessions) * total));
  const by = ss.channels.map((c) => {
    const t = ga.get(c.channel) ?? c.sessions;
    const a = Math.min(t, Math.round(share(c.short, c.sessions) * t));
    return { channel: c.channel, sessions: t, automated: a, real: t - a };
  });
  return { total, automated: auto, real: total - auto, channels: by };
}
const pct = (n, d) => (d ? Math.round((100 * n) / d) : 0);

// Sessions by channel and in-app browser (page_view rows). An unknown value is summed into '(other)' so the public file only
// ever holds the names above.
export function inAppRows(list, dim) {
  const by = new Map();
  for (const r of list) {
    let ch = r.sessionDefaultChannelGroup || "(not set)";
    if (!/^[A-Za-z ()-]{1,40}$/.test(ch)) ch = "(other)"; // never lose the snapshot over an odd channel name
    let app = r[dim] || "(not set)";
    if (app !== "(not set)" && !IN_APPS.includes(app)) app = "(other)";
    const k = `${ch}\u0000${app}`;
    const o = by.get(k) ?? { channel: ch, in_app: app, sessions: 0, engagedSessions: 0, views: 0 };
    o.sessions += r.sessions ?? 0; o.engagedSessions += r.engagedSessions ?? 0; o.views += r.eventCount ?? 0;
    by.set(k, o);
  }
  return [...by.values()].sort((a, b) => b.sessions - a.sessions || a.channel.localeCompare(b.channel) || a.in_app.localeCompare(b.in_app));
}
const appLine = (list) => list.map((r) => `${r.in_app} ${r.sessions} (${r.engagedSessions} engaged)`).join(", ");

// Sessions by source (Q50, owner asked about Bing 2027-01-01): GA's sessionSource mapped onto a fixed list of search engines
// and assistants, with its kind. Anything else is 'other', so the public file never holds a raw referrer.
export const SOURCES = { google: "search", bing: "search", yahoo: "search", duckduckgo: "search", ecosia: "search",
  "chatgpt.com": "assistant", "perplexity.ai": "assistant", gemini: "assistant", copilot: "assistant", "meta.ai": "assistant",
  direct: "direct", "(not set)": "other", other: "other" };
const SOURCE_RULES = [
  ["gemini", /^(gemini|bard)(\.google\.com)?$/],
  // google, google.com, google.co.uk, google.com.au and the Google app; never news.google.com or other subdomains, never google.xyz
  ["google", /^(google(\.com?)?(\.[a-z]{2})?|com\.google\.android\.googlequicksearchbox)$/],
  ["copilot", /^copilot(\.microsoft\.com|\.cloud\.microsoft|\.com)?$/],
  ["bing", /^([a-z]{1,2}\.)?bing(\.com)?$/], // bing, cn.bing.com, m.bing.com
  ["yahoo", /^(yahoo|([a-z]{1,2}\.)?search\.yahoo\.(com|co\.[a-z]{2}|[a-z]{2}))$/], // yahoo, search.yahoo.com, r.search.yahoo.com; the portal (yahoo.com, uk.yahoo.com) is not search: 'other' on purpose
  ["duckduckgo", /^((html|lite)\.)?duckduckgo(\.com)?$/],
  ["ecosia", /^ecosia(\.org)?$/],
  ["chatgpt.com", /^(chatgpt(\.com)?|chat\.openai\.com|openai)$/],
  ["perplexity.ai", /^perplexity(\.ai)?$/],
  ["meta.ai", /^meta\.ai$/],
];
export function sourceName(raw) {
  const s = String(raw ?? "").trim().toLowerCase().replace(/^www\./, "");
  if (!s || s === "(not set)") return "(not set)";
  if (s === "(direct)") return "direct";
  for (const [name, re] of SOURCE_RULES) if (re.test(s)) return name;
  return "other";
}
export function sourceRows(list) {
  const by = new Map();
  for (const r of list) {
    const name = sourceName(r.sessionSource);
    const o = by.get(name) ?? { source: name, kind: SOURCES[name], sessions: 0, engagedSessions: 0 };
    o.sessions += r.sessions ?? 0; o.engagedSessions += r.engagedSessions ?? 0;
    by.set(name, o);
  }
  return [...by.values()].sort((a, b) => b.sessions - a.sessions || a.source.localeCompare(b.source));
}

// section_time capped at 600 s per section per page view (owner 2026-12-24: one /states/ board event was 7,858 s, a tab left
// open). The tracker caps from the release that added CAP; older events are capped here: rows split finely (page, minute,
// screen, city, browser, OS) so most hold one event, and a row's seconds count at most 600 x its events. Totals only leave.
export const SECTION_CAP_S = 600;
export const SECTION_SPLIT = ["pagePath", "dateHourMinute", "screenResolution", "city", "browser", "operatingSystem"];
export function sectionTotals(list, names, kindViews = {}) {
  const by = new Map();
  for (const r of list) {
    const k = `${r[names.page_type] || "(not set)"}/${r[names.section] || "(not set)"}`;
    const o = by.get(k) ?? { page_type: r[names.page_type] || "(not set)", section: r[names.section] || "(not set)", events: 0, seconds_raw: 0, seconds: 0, rows_over_cap: 0 };
    const n = r.eventCount ?? 0, sec = r[names.seconds] ?? 0;
    o.events += n; o.seconds_raw += sec; o.seconds += Math.min(sec, SECTION_CAP_S * n);
    if (sec > SECTION_CAP_S * n) o.rows_over_cap += 1;
    by.set(k, o);
  }
  return [...by.values()].map((o) => ({ ...o, avg_s: o.events ? Math.round(o.seconds / o.events) : null,
    reach_pct: kindViews[o.page_type] ? pct(o.events, kindViews[o.page_type]) : null }))
    .sort((a, b) => b.seconds - a.seconds || a.page_type.localeCompare(b.page_type) || a.section.localeCompare(b.section));
}

// Time buckets sent by the tracker from the 2026-12-24 evening release (owner: histogram of time per page view and per section).
export const BUCKETS = ["0-2", "2-5", "5-10", "10-20", "20-40", "40-90", "90-180", "180-600", "600+"];
export function histograms(list, keyOf, bucketOf) {
  const by = new Map();
  for (const r of list) {
    const k = keyOf(r), b = bucketOf(r);
    if (!BUCKETS.includes(b)) continue; // '(not set)': events sent before buckets existed
    const o = by.get(k) ?? { key: k, n: 0, buckets: {} };
    o.n += r.eventCount ?? 0; o.buckets[b] = (o.buckets[b] ?? 0) + (r.eventCount ?? 0);
    by.set(k, o);
  }
  return [...by.values()].sort((a, b) => b.n - a.n || a.key.localeCompare(b.key));
}
const histLine = (h) => `${h.key} (${h.n}): ` + BUCKETS.filter((b) => h.buckets[b]).map((b) => `${b} s ${pct(h.buckets[b], h.n)}%`).join(", ");

const DOMAIN = /^[a-z0-9.-]+\.[a-z]{2,}$/i;
export function validate(snapshot, allowedPaths) {
  const s = JSON.stringify(snapshot);
  for (const k of ["access_token", "private_key", "client_email", "clientId", "userId", "sessionId", "user_pseudo_id"]) {
    if (new RegExp(`"${k}"\\s*:`).test(s)) throw new Error(`forbidden field ${k}`);
  }
  if (snapshot.visibility !== "public-summary" || snapshot.property !== PROPERTY) throw new Error("bad identity");
  for (const w of Object.values(snapshot.windows ?? {})) {
    for (const r of w.pages ?? []) if (!allowedPaths.has(r.pagePath) && r.pagePath !== "(other paths, summed)") throw new Error(`path ${r.pagePath}`);
    for (const c of w.short_sessions?.channels ?? []) if (!/^[A-Za-z ()-]{1,40}$/.test(c.channel)) throw new Error(`channel ${c.channel}`);
    for (const r of [...(w.outbound ?? []), ...(w.camera_source ?? [])]) if (r.link_domain && !DOMAIN.test(r.link_domain) && r.link_domain !== "(not set)") throw new Error(`domain ${r.link_domain}`);
    for (const h of [...(w.page_time ?? []), ...(w.section_buckets ?? [])]) {
      if (!/^[a-z_()/ ]{1,60}$/.test(h.key)) throw new Error(`histogram ${h.key}`);
      for (const b of Object.keys(h.buckets)) if (!BUCKETS.includes(b)) throw new Error(`bucket ${b}`);
    }
    for (const r of w.in_app ?? []) {
      if (!/^[A-Za-z ()-]{1,40}$/.test(r.channel)) throw new Error(`channel ${r.channel}`);
      if (![...IN_APPS, "(not set)", "(other)"].includes(r.in_app)) throw new Error(`in_app ${r.in_app}`);
    }
    for (const r of w.sources ?? []) {
      if (!Object.hasOwn(SOURCES, r.source) || r.kind !== SOURCES[r.source]) throw new Error(`source ${r.source}`);
      if (Object.keys(r).some((k) => !["source", "kind", "sessions", "engagedSessions"].includes(k))) throw new Error("source row field");
      for (const k of ["sessions", "engagedSessions"]) if (!Number.isFinite(r[k]) || r[k] < 0) throw new Error(`source ${k}`);
    }
    for (const r of w.sections ?? []) for (const k of ["page_type", "section"]) if (!/^[a-z_()]{1,30}$/.test(r[k].replace(/ /g, ""))) throw new Error(`${k} ${r[k]}`);
  }
  return true;
}

async function token(credentials) {
  const res = await fetch("https://oauth2.googleapis.com/token", { method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ grant_type: "urn:ietf:params:oauth:grant-type:jwt-bearer", assertion: assertion(credentials) }),
    signal: AbortSignal.timeout(30_000) });
  const p = await res.json();
  if (!res.ok || !p.access_token) throw new Error(`OAuth token exchange failed (${res.status}): ${p.error ?? ""} ${p.error_description ?? ""}`);
  return p.access_token;
}

async function api(path, tok, body) {
  const res = await fetch(`${API}/${path}`, { method: body ? "POST" : "GET", body: body ? JSON.stringify(body) : undefined,
    headers: { Authorization: `Bearer ${tok}`, "Content-Type": "application/json" }, signal: AbortSignal.timeout(30_000) });
  const text = await res.text();
  if (!res.ok) throw new Error(`${path} returned ${res.status}: ${text.slice(0, 400)}`);
  return JSON.parse(text);
}

const ev = (name) => ({ filter: { fieldName: "eventName", stringFilter: { value: name, matchType: "EXACT" } } });

async function windowReport(tok, w, names, allowedPaths) {
  const run = (body) => api(`${PROPERTY}:runReport`, tok, { dateRanges: [{ startDate: w.startDate, endDate: w.endDate }], limit: 500, ...body }).then(rows);
  const runAll = async (body) => {
    const out = [];
    for (let offset = 0; offset < 100_000; offset += 10_000) {
      const rep = await api(`${PROPERTY}:runReport`, tok, { dateRanges: [{ startDate: w.startDate, endDate: w.endDate }], limit: 10_000, offset, ...body });
      out.push(...rows(rep));
      if (out.length >= (rep.rowCount ?? 0) || !(rep.rows ?? []).length) break;
    }
    return out;
  };
  const out = { start: w.startDate, end: w.endDate };
  const [tot] = await run({ metrics: ["sessions", "screenPageViews", "engagedSessions", "userEngagementDuration", "activeUsers"].map((name) => ({ name })) });
  out.totals = tot ?? { sessions: 0, screenPageViews: 0, engagedSessions: 0, userEngagementDuration: 0, activeUsers: 0 };
  out.channels = await run({ dimensions: [{ name: "sessionDefaultChannelGroup" }], metrics: [{ name: "sessions" }, { name: "engagedSessions" }], orderBys: [{ metric: { metricName: "sessions" }, desc: true }] });
  const pageList = await runAll({ dimensions: [{ name: "pagePath" }],
    metrics: ["sessions", "screenPageViews", "engagedSessions", "userEngagementDuration"].map((name) => ({ name })) });
  out.page_kinds = kindRows(pageList);
  out.pages = pageRows(pageList, allowedPaths);
  try {
    out.short_sessions = shortSessions(await runAll({ dimensions: SHORT_DIMS.map((name) => ({ name })),
      metrics: ["sessions", "engagedSessions", "userEngagementDuration"].map((name) => ({ name })) }));
  } catch (err) {
    // Keep the rest of the snapshot if GA refuses this one query; only the HTTP status is kept.
    const code = String(err.message).match(/returned (\d{3})/)?.[1] ?? "error";
    console.log(`::warning::short-session query refused (${code}): ${String(err.message).slice(0, 300)}`);
    out.short_sessions = { skipped: `GA refused the query (${code})` };
  }
  if (names.section && names.page_type) {
    const kindViews = Object.fromEntries(out.page_kinds.map((k) => [k.kind, k.screenPageViews]));
    if (names.seconds) {
      try {
        out.sections = sectionTotals(await runAll({ dimensions: [names.page_type, names.section, ...SECTION_SPLIT].map((name) => ({ name })),
          metrics: [{ name: "eventCount" }, { name: names.seconds }], dimensionFilter: ev("section_time") }), names, kindViews);
      } catch (err) {
        const code = String(err.message).match(/returned (\d{3})/)?.[1] ?? "error";
        console.log(`::warning::split section_time query refused (${code}); uncapped totals instead`);
        out.sections = sectionTotals(await run({ dimensions: [{ name: names.page_type }, { name: names.section }],
          metrics: [{ name: "eventCount" }, { name: names.seconds }], dimensionFilter: ev("section_time") }), names, kindViews);
        out.sections_uncapped = true;
      }
    }
    out.camera_open = await run({ dimensions: [{ name: names.page_type }, { name: names.section }], metrics: [{ name: "eventCount" }], dimensionFilter: ev("camera_open") });
    if (names.time_bucket) {
      const [pt, sec, tb] = [names.page_type, names.section, names.time_bucket];
      out.page_time = histograms(await run({ dimensions: [{ name: pt }, { name: tb }], metrics: [{ name: "eventCount" }], dimensionFilter: ev("page_time") }),
        (r) => r[pt] || "(not set)", (r) => r[tb]);
      out.section_buckets = histograms(await run({ dimensions: [{ name: pt }, { name: sec }, { name: tb }], metrics: [{ name: "eventCount" }], dimensionFilter: ev("section_time") }),
        (r) => `${r[pt] || "(not set)"}/${r[sec] || "(not set)"}`, (r) => r[tb]);
    }
    if (names.link_domain) {
      out.camera_source = await run({ dimensions: [{ name: names.page_type }, { name: names.link_domain }], metrics: [{ name: "eventCount" }], dimensionFilter: ev("camera_source"),
        orderBys: [{ metric: { metricName: "eventCount" }, desc: true }] });
    }
  }
  if (names.in_app) {
    try {
      out.in_app = inAppRows(await run({ dimensions: [{ name: "sessionDefaultChannelGroup" }, { name: names.in_app }],
        metrics: [{ name: "sessions" }, { name: "engagedSessions" }, { name: "eventCount" }], dimensionFilter: ev("page_view") }), names.in_app);
    } catch (err) {
      const code = String(err.message).match(/returned (\d{3})/)?.[1] ?? "error";
      console.log(`::warning::in_app query refused (${code}): ${String(err.message).slice(0, 300)}`);
      out.in_app_skipped = `GA refused the query (${code})`;
    }
  }
  try {
    out.sources = sourceRows(await runAll({ dimensions: [{ name: "sessionSource" }], metrics: [{ name: "sessions" }, { name: "engagedSessions" }] }));
  } catch (err) {
    const code = String(err.message).match(/returned (\d{3})/)?.[1] ?? "error";
    console.log(`::warning::source query refused (${code}): ${String(err.message).slice(0, 300)}`);
    out.sources_skipped = `GA refused the query (${code})`;
  }
  out.outbound = names.link_domain ? await run({ dimensions: [{ name: names.link_domain }], metrics: [{ name: "eventCount" }], dimensionFilter: ev("outbound_link"),
    orderBys: [{ metric: { metricName: "eventCount" }, desc: true }] }) : null;
  return out;
}

const n0 = (x) => (x == null ? "-" : Math.round(x).toLocaleString("en-US"));
export function markdown(s) {
  const L = [`# Google Analytics snapshot ${s.collected_at.slice(0, 10)}`, "",
    `Read-only, totals only (D44). Collected ${s.collected_at}. Property ${s.property}. Tag live since ${GA_START}; our own Playwright checks are not counted (navigator.webdriver).`,
    s.custom_missing.length ? `Custom definitions not found in GA (their reports skipped): ${s.custom_missing.join(", ")}.` : `Custom definitions found: ${[...WANT_DIMS, "seconds"].join(", ")}.`,
    "GA has no median: engagement below is an average (userEngagementDuration / views)."];
  for (const [name, w] of Object.entries(s.windows)) {
    const t = w.totals;
    L.push("", `## ${name === "yesterday" ? "Yesterday" : "Since the tag went live"} (${w.start} to ${w.end}${name === "to_date" ? ", today partial" : ""})`, "",
      `${n0(t.sessions)} sessions, ${n0(t.screenPageViews)} page views, ${n0(t.engagedSessions)} engaged sessions, ${n0(t.activeUsers)} users, ` +
      `average ${t.screenPageViews ? Math.round(t.userEngagementDuration / t.screenPageViews) : "-"} s engaged per view.`);
    if (w.channels?.length) L.push(`Channels (sessions, engaged): ${w.channels.map((c) => `${c.sessionDefaultChannelGroup} ${c.sessions}${c.engagedSessions != null ? ` (${c.engagedSessions} engaged)` : ""}`).join(", ")}.`);
    const ss = w.short_sessions;
    if (ss?.skipped) L.push(`Under ${SHORT_S} s engaged: not measured (${ss.skipped}).`);
    if (ss?.channels?.length) {
      const d = ss.channels.find((c) => c.channel === "Direct");
      const kinds = (c) => Object.entries(c.short_by_landing_kind).sort((a, b) => b[1] - a[1]).map(([k, n]) => `${k} ${n}`).join(", ");
      const sc = scaledShort(ss, t.sessions ?? 0, w.channels ?? []);
      const dc = sc.channels.find((c) => c.channel === "Direct");
      L.push(`Of ${n0(sc.total)} sessions: about ${n0(sc.real)} real people (${pct(sc.real, sc.total)}%), about ${n0(sc.automated)} likely automated ` +
        `(${pct(sc.automated, sc.total)}%, under ${ss.under_s} s engaged); ${n0(t.engagedSessions)} engaged.` +
        ` By channel (real / likely automated): ${sc.channels.map((c) => `${c.channel} ${c.real}/${c.automated}`).join(", ")}.` +
        (d && dc?.automated ? ` Direct's likely automated sessions land on ${kinds(d)} (row counts).` : ""),
        `<sub>Estimate: GA gives no per-session rows, so sessions are judged by rows split by 9 session dimensions (${ss.sessions_in_single_rows} of ${ss.sessions} alone in their row); ` +
          `each channel's share under ${ss.under_s} s (${ss.short} of ${ss.sessions} row sessions in all) is applied to GA's own session count, so the two parts add up to GA's total.</sub>`);
    }
    if (w.page_kinds?.length) L.push(`Page kinds from the path (views, sessions, engaged, avg s/view): ${w.page_kinds.map((r) => `${r.kind} ${r.screenPageViews}/${r.sessions}/${r.engagedSessions}/${r.avg_engagement_s_per_view ?? "-"}`).join(", ")}.`);
    if (w.pages?.length) {
      L.push("", "| Page | Views | Sessions | Engaged | Avg s/view |", "|---|---:|---:|---:|---:|");
      for (const r of w.pages.slice(0, 25)) L.push(`| ${r.pagePath} | ${r.screenPageViews} | ${r.sessions} | ${r.engagedSessions} | ${r.avg_engagement_s_per_view ?? "-"} |`);
      if (w.pages.length > 25) L.push(`| (${w.pages.length - 25} more in the JSON) | | | | |`);
    }
    if (w.sections?.length) {
      const over = w.sections.reduce((a, r) => a + r.rows_over_cap, 0);
      L.push("", `Sections on screen (page kind/section: reach = section_time events per 100 views of that kind, average s per event, total s; ` +
        (w.sections_uncapped ? "NOT capped: GA refused the split query" : `each view's section capped at ${SECTION_CAP_S} s${over ? `, ${over} capped` : ""}`) + "):",
        w.sections.map((r) => `${r.page_type}/${r.section} ${r.reach_pct ?? "-"}%, ${r.avg_s ?? "-"} s, ${n0(r.seconds)} s`).join("; ") + ".",
        "<sub>Reach is an estimate: a view hidden and shown again can send a section twice; under 2 s on screen sends nothing.</sub>");
    }
    if (w.page_time?.length) L.push("", "Time per page view (page_time, active visible seconds; stops 60 s after the last scroll, touch, key or pointer move; from the 2026-12-24 evening release; page kind (views): bucket share):",
      ...w.page_time.map((h) => `- ${histLine(h)}`));
    if (w.section_buckets?.length) L.push("", "Time per section event (section_time with a bucket, same release; page kind/section (events): bucket share):",
      ...w.section_buckets.map((h) => `- ${histLine(h)}`));
    if (w.camera_open?.length) L.push(`Camera picture taps (camera_open; before the 2026-12-24 evening release any tap on a camera card, link included): ${w.camera_open.map((r) => `${r[s.custom.page_type]}/${r[s.custom.section]} ${r.eventCount}`).join(", ")}.`);
    if (w.camera_source?.length) L.push(`Camera 'Newest image from' link taps (camera_source, from the 2026-12-24 evening release): ${w.camera_source.map((r) => `${r[s.custom.page_type]} to ${r[s.custom.link_domain]} ${r.eventCount}`).join(", ")}.`);
    if (w.in_app_skipped) L.push(`In-app browsers: not measured (${w.in_app_skipped}).`);
    if (w.in_app?.length) {
      const direct = w.in_app.filter((r) => r.channel === "Direct");
      const all = inAppRows(w.in_app.map((r) => ({ sessionDefaultChannelGroup: "all", in_app: r.in_app, sessions: r.sessions, engagedSessions: r.engagedSessions, eventCount: r.views })), "in_app");
      L.push(`In-app browsers (in_app on page_view, from the 2026-12-26 release; '(not set)' = views before that release or before in_app was registered in GA; 'none' = no listed app (also apps we do not name); sessions (engaged), a session can count under two values): Direct: ${direct.length ? appLine(direct) : "no Direct sessions"}. All channels: ${appLine(all)}.`);
    }
    if (w.sources_skipped) L.push(`Sessions by source: not measured (${w.sources_skipped}).`);
    if (w.sources?.length) L.push(`Sessions by source (engaged; search engines and assistants from a fixed list, every other referrer summed as 'other'): ` +
      `${w.sources.map((r) => `${r.source} ${r.sessions} (${r.engagedSessions})`).join(", ")}.`);
    if (w.outbound?.length) L.push(`Official-link taps by domain: ${w.outbound.map((r) => `${r[s.custom.link_domain]} ${r.eventCount}`).join(", ")}.`);
  }
  return `${L.join("\n")}\n`;
}

async function allowlist() {
  const res = await fetch(`${SITE}/sitemap.xml`, { signal: AbortSignal.timeout(30_000) });
  if (!res.ok) throw new Error(`sitemap HTTP ${res.status}`);
  const xml = await res.text();
  return new Set([...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map((m) => new URL(m[1].trim()).pathname));
}

async function main() {
  const allowedPaths = await allowlist();
  if (process.argv.includes("--validate-existing")) {
    const files = (await readdir(outputDir).catch(() => [])).filter((f) => /^\d{4}-\d{2}-\d{2}\.json$/.test(f));
    // Older snapshots may list a page since removed from the sitemap: validate those against the paths they already held.
    for (const f of files) {
      const snap = JSON.parse(await readFile(join(outputDir, f), "utf8"));
      const own = new Set([...allowedPaths, ...Object.values(snap.windows ?? {}).flatMap((w) => (w.pages ?? []).map((r) => r.pagePath))]);
      validate(snap, f === files.at(-1) ? allowedPaths : own);
    }
    console.log(`Validated ${files.length} GA snapshot files.`);
    return;
  }
  const raw = process.env.GSC_SERVICE_ACCOUNT_JSON;
  if (!raw) throw new Error("GSC_SERVICE_ACCOUNT_JSON is required.");
  const credentials = JSON.parse(raw);
  const tok = await token(credentials);
  let meta;
  try {
    meta = await api(`${PROPERTY}/metadata`, tok);
  } catch (err) {
    // 2026-12-22: the Data API was not enabled in the service account's GCP project. Say so without a red run every day.
    if (/ 403: .*(has not been used|is disabled|SERVICE_DISABLED)/s.test(String(err.message))) {
      console.log("::warning::Google Analytics Data API is not enabled in the service account's GCP project; no snapshot (OWNER asks).");
      return;
    }
    throw err;
  }
  const { found, missing } = customNames(meta);
  const snapshot = { schema_version: 1, site: "conditions-now", visibility: "public-summary", property: PROPERTY,
    collected_at: new Date().toISOString(), custom: found, custom_missing: missing, windows: {} };
  for (const w of windows()) snapshot.windows[w.name] = await windowReport(tok, w, found, allowedPaths);
  validate(snapshot, allowedPaths);
  await mkdir(outputDir, { recursive: true });
  const date = snapshot.collected_at.slice(0, 10);
  await writeFile(join(outputDir, `${date}.json`), `${JSON.stringify(snapshot, null, 2)}\n`);
  await writeFile(join(outputDir, `${date}.md`), markdown(snapshot));
  const t = snapshot.windows.to_date.totals;
  console.log(`GA snapshot ${date}: ${t.sessions} sessions, ${t.screenPageViews} views since ${snapshot.windows.to_date.start}; missing: ${missing.join(", ") || "none"}`);
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  await main();
}
