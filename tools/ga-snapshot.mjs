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
export const WANT_DIMS = ["section", "page_type", "link_domain"];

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
    for (const r of w.outbound ?? []) if (r.link_domain && !DOMAIN.test(r.link_domain) && r.link_domain !== "(not set)") throw new Error(`domain ${r.link_domain}`);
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
    out.section_time = await run({ dimensions: [{ name: names.page_type }, { name: names.section }],
      metrics: [{ name: "eventCount" }, ...(names.seconds ? [{ name: names.seconds }] : [])], dimensionFilter: ev("section_time") });
    out.camera_open = await run({ dimensions: [{ name: names.page_type }, { name: names.section }], metrics: [{ name: "eventCount" }], dimensionFilter: ev("camera_open") });
  }
  out.outbound = names.link_domain ? await run({ dimensions: [{ name: names.link_domain }], metrics: [{ name: "eventCount" }], dimensionFilter: ev("outbound_link"),
    orderBys: [{ metric: { metricName: "eventCount" }, desc: true }] }) : null;
  return out;
}

const n0 = (x) => (x == null ? "-" : Math.round(x).toLocaleString("en-US"));
export function markdown(s) {
  const L = [`# Google Analytics snapshot ${s.collected_at.slice(0, 10)}`, "",
    `Read-only, totals only (D44). Collected ${s.collected_at}. Property ${s.property}. Tag live since ${GA_START}; our own Playwright checks are not counted (navigator.webdriver).`,
    s.custom_missing.length ? `Custom definitions not found in GA (their reports skipped): ${s.custom_missing.join(", ")}.` : "Custom definitions found: section, page_type, link_domain, seconds.",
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
      L.push(`Under ${ss.under_s} s engaged ('likely automated', estimate): ${ss.short} of ${ss.sessions} sessions` +
        (d ? `; Direct ${d.short} of ${d.sessions}${d.short ? ` (landing on ${kinds(d)})` : ""}` : "") + `; by channel: ` +
        ss.channels.map((c) => `${c.channel} ${c.short}/${c.sessions}`).join(", ") + ".",
        `Real people, roughly: ${ss.sessions - ss.short} sessions over ${ss.under_s} s, ${n0(t.engagedSessions)} engaged. ` +
        `(Estimate: GA gives no per-session rows; ${ss.sessions_in_single_rows} of ${ss.sessions} sessions were alone in their row; the rest are judged by their row's average` +
          (ss.sessions !== t.sessions ? `; the split rows count ${ss.sessions} sessions against GA's ${n0(t.sessions)} (GA's session counts are approximate, and a session can fall in two rows)` : "") + ".)");
    }
    if (w.page_kinds?.length) L.push(`Page kinds from the path (views, sessions, engaged, avg s/view): ${w.page_kinds.map((r) => `${r.kind} ${r.screenPageViews}/${r.sessions}/${r.engagedSessions}/${r.avg_engagement_s_per_view ?? "-"}`).join(", ")}.`);
    if (w.pages?.length) {
      L.push("", "| Page | Views | Sessions | Engaged | Avg s/view |", "|---|---:|---:|---:|---:|");
      for (const r of w.pages.slice(0, 25)) L.push(`| ${r.pagePath} | ${r.screenPageViews} | ${r.sessions} | ${r.engagedSessions} | ${r.avg_engagement_s_per_view ?? "-"} |`);
      if (w.pages.length > 25) L.push(`| (${w.pages.length - 25} more in the JSON) | | | | |`);
    }
    if (w.section_time?.length) {
      const [pt, sec] = [s.custom.page_type, s.custom.section];
      L.push("", "Seconds on screen by section (section_time events; page kind / section: events, seconds):",
        w.section_time.sort((a, b) => (b[s.custom.seconds] ?? 0) - (a[s.custom.seconds] ?? 0))
          .map((r) => `${r[pt]}/${r[sec]} ${r.eventCount}${s.custom.seconds ? `, ${n0(r[s.custom.seconds])} s` : ""}`).join("; ") + ".");
    }
    if (w.camera_open?.length) L.push(`Camera taps: ${w.camera_open.map((r) => `${r[s.custom.page_type]}/${r[s.custom.section]} ${r.eventCount}`).join(", ")}.`);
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
