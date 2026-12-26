import { createSign } from "node:crypto";
import { readFile, readdir, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { join, resolve } from "node:path";

const rootDir = fileURLToPath(new URL("../", import.meta.url));
const SITEMAP = "https://conditionsnow.com/sitemap.xml";
const outputDir = join(rootDir, "ops", "gsc-snapshots");
const property = "sc-domain:conditionsnow.com";

export function base64url(value) {
  return Buffer.from(value)
    .toString("base64")
    .replace(/=/g, "")
    .replace(/\+/g, "-")
    .replace(/\//g, "_");
}

export function buildServiceAccountAssertion(credentials, nowSeconds = Math.floor(Date.now() / 1000)) {
  const header = base64url(JSON.stringify({ alg: "RS256", typ: "JWT" }));
  const claims = base64url(
    JSON.stringify({
      iss: credentials.client_email,
      scope: "https://www.googleapis.com/auth/webmasters.readonly",
      aud: "https://oauth2.googleapis.com/token",
      iat: nowSeconds,
      exp: nowSeconds + 3600,
    }),
  );
  const unsigned = `${header}.${claims}`;
  const signer = createSign("RSA-SHA256");
  signer.update(unsigned);
  signer.end();
  return `${unsigned}.${base64url(signer.sign(credentials.private_key))}`;
}

export function isoDate(date) {
  return date.toISOString().slice(0, 10);
}

export function performanceWindow(now = new Date()) {
  const end = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() - 2));
  const start = new Date(end);
  start.setUTCDate(start.getUTCDate() - 27);
  return { startDate: isoDate(start), endDate: isoDate(end) };
}

export function finalizedThroughFromProbe(payload, fallbackDate) {
  const firstIncomplete = payload?.metadata?.first_incomplete_date;
  if (!firstIncomplete) return { date: fallbackDate, basis: "conservative-two-day-lag" };
  const cutoff = new Date(`${firstIncomplete}T00:00:00Z`);
  cutoff.setUTCDate(cutoff.getUTCDate() - 1);
  return { date: isoDate(cutoff), basis: "gsc-first-incomplete-date" };
}

export function summarizeInspection(url, payload) {
  const result = payload?.inspectionResult?.indexStatusResult ?? {};
  const indexed = result.verdict === "PASS";
  return {
    url,
    indexed,
    verdict: result.verdict ?? "UNKNOWN",
    coverage_state: result.coverageState ?? "UNKNOWN",
    indexing_state: result.indexingState ?? "UNKNOWN",
    page_fetch_state: result.pageFetchState ?? "UNKNOWN",
    robots_txt_state: result.robotsTxtState ?? "UNKNOWN",
    last_crawl_time: result.lastCrawlTime ?? null,
  };
}

export function normalizePageRows(rows = []) {
  return rows.map((row) => {
    const impressions = row.impressions ?? 0;
    return {
      url: row.keys?.[0] ?? "UNKNOWN",
      clicks: row.clicks ?? 0,
      impressions,
      ctr_percent: impressions > 0 ? Number(((row.ctr ?? 0) * 100).toFixed(2)) : null,
      average_position: impressions > 0 ? Number((row.position ?? 0).toFixed(2)) : null,
    };
  });
}

export function normalizeAggregate(row = {}) {
  const impressions = row.impressions ?? 0;
  return {
    latest_known_impressions: impressions,
    latest_known_clicks: row.clicks ?? 0,
    latest_known_ctr_percent: impressions > 0 ? Number(((row.ctr ?? 0) * 100).toFixed(2)) : null,
    latest_known_average_position: impressions > 0 ? Number((row.position ?? 0).toFixed(2)) : null,
  };
}

export function validatePublicSnapshot(snapshot, allowedUrls) {
  const required = ["schema_version", "site", "property", "visibility", "collection_mode", "collected_at", "data_through", "gsc"];
  for (const field of required) {
    if (snapshot[field] === undefined || snapshot[field] === null || snapshot[field] === "") {
      throw new Error(`Snapshot is missing required field: ${field}`);
    }
  }
  if (snapshot.visibility !== "public-summary" || snapshot.site !== "conditions-now" || snapshot.property !== property) {
    throw new Error("Snapshot identity or visibility is invalid for the public Conditions Now repository.");
  }
  if (snapshot.gsc?.priority_inspection?.indexing_requested !== false) {
    throw new Error("Public snapshots must record that indexing was not requested.");
  }
  const serialized = JSON.stringify(snapshot);
  for (const forbiddenKey of ["access_token", "refresh_token", "private_key", "client_email", "query_rows", "raw_queries"]) {
    if (new RegExp(`"${forbiddenKey}"\\s*:`).test(serialized)) {
      throw new Error(`Snapshot contains forbidden field: ${forbiddenKey}`);
    }
  }
  const lowNames = new Set([...QUERY_FAMILIES.map(([name]) => name), NAME_ONLY]);
  if (/"(query|keys)"\s*:/.test(JSON.stringify(snapshot.gsc?.low_ctr_pages ?? {}))
    || (snapshot.gsc?.low_ctr_pages?.pages ?? []).some((page) => (page.families ?? []).some((row) => !lowNames.has(row.family)))) {
    throw new Error("Low-CTR pages must hold family totals only, never query text.");
  }
  if (!(allowedUrls instanceof Set) || allowedUrls.size === 0) {
    throw new Error("A non-empty checked-in URL allowlist is required for snapshot validation.");
  }
  const publicRows = [
    ...(snapshot.gsc?.performance?.page_rows ?? []).map((item) => item.url),
    ...(snapshot.gsc?.fresh_performance?.page_rows ?? []).map((item) => item.url),
    ...(snapshot.gsc?.webcam_queries?.page_rows ?? []).map((item) => item.url),
    ...(snapshot.gsc?.low_ctr_pages?.pages ?? []).map((item) => item.url),
    ...(snapshot.gsc?.priority_inspection?.urls ?? []).map((item) => item.url),
    ...(snapshot.gsc?.priority_inspection?.unknown_urls ?? []),
  ];
  for (const url of publicRows) {
    if (!allowedUrls.has(url)) {
      throw new Error(`Snapshot contains a URL outside the checked-in allowlist: ${url}`);
    }
  }
  return true;
}

async function apiJson(url, accessToken, options = {}) {
  const response = await fetch(url, {
    ...options,
    signal: options.signal ?? AbortSignal.timeout(30_000),
    headers: {
      Authorization: `Bearer ${accessToken}`,
      "Content-Type": "application/json",
      ...(options.headers ?? {}),
    },
  });
  const text = await response.text();
  if (!response.ok) {
    throw new Error(`${options.method ?? "GET"} ${url} returned ${response.status}: ${text.slice(0, 500)}`);
  }
  return text ? JSON.parse(text) : {};
}

async function getAccessToken(credentials) {
  const body = new URLSearchParams({
    grant_type: "urn:ietf:params:oauth:grant-type:jwt-bearer",
    assertion: buildServiceAccountAssertion(credentials),
  });
  const response = await fetch("https://oauth2.googleapis.com/token", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
    signal: AbortSignal.timeout(30_000),
  });
  const payload = await response.json();
  if (!response.ok || !payload.access_token) {
    throw new Error(`OAuth token exchange failed (${response.status}): ${JSON.stringify(payload)}`);
  }
  return payload.access_token;
}

async function querySearchAnalytics(accessToken, request) {
  const encodedProperty = encodeURIComponent(property);
  return apiJson(
    `https://www.googleapis.com/webmasters/v3/sites/${encodedProperty}/searchAnalytics/query`,
    accessToken,
    { method: "POST", body: JSON.stringify(request) },
  );
}

async function getSitemap(accessToken, sitemapUrl) {
  return apiJson(
    `https://www.googleapis.com/webmasters/v3/sites/${encodeURIComponent(property)}/sitemaps/${encodeURIComponent(sitemapUrl)}`,
    accessToken,
  );
}

async function inspectUrl(accessToken, url) {
  return apiJson("https://searchconsole.googleapis.com/v1/urlInspection/index:inspect", accessToken, {
    method: "POST",
    body: JSON.stringify({ inspectionUrl: url, siteUrl: property, languageCode: "en-US" }),
  });
}

export function sitemapCounts(payload) {
  const contents = payload.contents ?? [];
  return {
    discovered_pages: contents
      .filter((item) => item.type === "web")
      .reduce((sum, item) => sum + Number(item.submitted ?? 0), 0),
    discovered_videos: contents
      .filter((item) => item.type === "video")
      .reduce((sum, item) => sum + Number(item.submitted ?? 0), 0),
  };
}

export function sitemapStatus(payload) {
  if (payload.isPending) return "Pending";
  if (Number(payload.errors ?? 0) > 0) return "Error";
  if (Number(payload.warnings ?? 0) > 0) return "Warning";
  return "Success";
}

// Conditions Now builds its pages in the collect workflow (no site/ folder in git): the live sitemap is the list of public
// pages, and every one of them is inspected (83 URLs on 2026-12-07; 6 in parallel).
async function liveMonitor() {
  const response = await fetch(SITEMAP);
  if (!response.ok) throw new Error(`sitemap HTTP ${response.status}`);
  const xml = await response.text();
  const urls = [...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map((match) => match[1].trim());
  return { sitemap: SITEMAP, urls };
}

async function publicUrlAllowlist(monitor) {
  return new Set(monitor.urls);
}

// GSC can report rows for URL variants that are not published pages (http://, query strings). They are omitted from the
// public summary, and only their count is kept (11-24: an http:// homepage row failed the snapshot).
export function keepPublishedPageRows(snapshot, allowedUrls) {
  const rows = snapshot.gsc.performance.page_rows;
  snapshot.gsc.performance.page_rows = rows.filter((row) => allowedUrls.has(row.url));
  snapshot.gsc.performance.page_rows_omitted = rows.length - snapshot.gsc.performance.page_rows.length;
  const fresh = snapshot.gsc.fresh_performance;
  if (fresh) {
    const freshRows = fresh.page_rows;
    fresh.page_rows = freshRows.filter((row) => allowedUrls.has(row.url));
    fresh.page_rows_omitted = freshRows.length - fresh.page_rows.length;
  }
  const cam = snapshot.gsc.webcam_queries;
  if (cam) {
    const camRows = cam.page_rows;
    cam.page_rows = camRows.filter((row) => allowedUrls.has(row.url));
    cam.page_rows_omitted = camRows.length - cam.page_rows.length;
  }
  return snapshot;
}

// Google shows a page as it was at its last crawl: a new title or layout counts in search only after that (found 2026-12-20:
// 73 of our 75 indexed pages were last crawled between 2026-11-27 and 2026-12-01).
export function crawlLine(urls = [], collectedAt) {
  const times = urls.map((item) => item.last_crawl_time).filter(Boolean).sort();
  const days = (time) => (new Date(collectedAt) - new Date(time)) / 86400000;
  if (!times.length) return "Google's last crawl: no page has a crawl date";
  return `Google's last crawl: ${times.filter((time) => days(time) <= 7).length} of ${urls.length} pages in the last 7 days, `
    + `${times.filter((time) => days(time) <= 14).length} in the last 14; half of the crawled pages before ${times[Math.floor(times.length / 2)].slice(0, 10)}; `
    + `${urls.length - times.length} never crawled`;
}

export function renderMarkdown(snapshot) {
  const performance = snapshot.gsc.performance;
  const inspection = snapshot.gsc.priority_inspection;
  const lines = [
    "# Conditions Now Search Console snapshot",
    "",
    `- Collected: ${snapshot.collected_at}`,
    `- Finalized performance data through: ${snapshot.data_through}`,
    `- Collection mode: ${snapshot.collection_mode}`,
    `- Sitemap: ${snapshot.gsc.sitemap_status}; ${snapshot.gsc.discovered_pages} discovered pages; last read ${snapshot.gsc.sitemap_last_read ?? "UNKNOWN"}`,
    `- 28-day performance: ${performance.latest_known_impressions} impressions, ${performance.latest_known_clicks} clicks, ${performance.latest_known_ctr_percent ?? "UNKNOWN"}${performance.latest_known_ctr_percent === null ? "" : "%"} CTR, average position ${performance.latest_known_average_position ?? "UNKNOWN"}`,
    `- Priority URL Inspection: ${inspection.indexed} of ${inspection.inspected} indexed; ${inspection.unknown} unknown`,
    `- ${crawlLine(inspection.urls, snapshot.collected_at)}`,
    `- Indexing requested: no`,
    "",
    "## Page-level performance",
    "",
    "| Page | Clicks | Impressions | CTR | Position |",
    "|---|---:|---:|---:|---:|",
  ];
  for (const row of performance.page_rows) {
    const ctr = row.ctr_percent === null ? "UNKNOWN" : `${row.ctr_percent}%`;
    lines.push(`| ${row.url} | ${row.clicks} | ${row.impressions} | ${ctr} | ${row.average_position ?? "UNKNOWN"} |`);
  }
  const prev = snapshot.gsc.previous_period;
  if (prev) lines.push("", `## Previous 28 days (${prev.period_start} to ${prev.period_end})`, "",
    `- ${prev.latest_known_impressions} impressions, ${prev.latest_known_clicks} clicks, ${prev.latest_known_ctr_percent ?? "UNKNOWN"}% CTR, average position ${prev.latest_known_average_position ?? "UNKNOWN"}`);
  const fam = snapshot.gsc.query_families;
  if (fam?.rows?.length) {
    lines.push("", `## Query families, 28 days (${fam.note})`, "", "| Family | Clicks | Impressions | CTR | Position |", "|---|---:|---:|---:|---:|");
    for (const row of fam.rows) lines.push(`| ${row.family} | ${row.latest_known_clicks} | ${row.latest_known_impressions} | ${row.latest_known_ctr_percent ?? "UNKNOWN"}% | ${row.latest_known_average_position ?? "UNKNOWN"} |`);
  }
  const daily = snapshot.gsc.daily;
  if (daily?.length) {
    lines.push("", "## Daily (finalized)", "", "| Date | Clicks | Impressions | Position |", "|---|---:|---:|---:|");
    for (const row of daily) lines.push(`| ${row.date} | ${row.clicks} | ${row.impressions} | ${row.average_position ?? "UNKNOWN"} |`);
  }
  const cam = snapshot.gsc.webcam_queries;
  if (cam) {
    const sum = (key) => cam.page_rows.reduce((total, row) => total + Number(row[key] ?? 0), 0);
    lines.push("", `## Webcam/camera queries (Q38 baseline; ${cam.period_start} to ${cam.period_end}; ${cam.filter})`, "",
      `- Total: ${sum("clicks")} clicks, ${sum("impressions")} impressions on ${cam.page_rows.length} pages`, "",
      "| Page | Clicks | Impressions | CTR | Position |", "|---|---:|---:|---:|---:|");
    for (const row of cam.page_rows) lines.push(`| ${row.url} | ${row.clicks} | ${row.impressions} | ${row.ctr_percent === null ? "UNKNOWN" : `${row.ctr_percent}%`} | ${row.average_position ?? "UNKNOWN"} |`);
  }
  const low = snapshot.gsc.low_ctr_pages;
  if (low) {
    lines.push("", `## Low-CTR pages, 28 days (${low.note})`, "");
    if (!low.pages.length) lines.push("- None.");
    for (const page of low.pages) {
      lines.push(`- ${page.url}: ${page.impressions} impressions, ${page.ctr_percent}% CTR, position ${page.average_position}; `
        + `${page.impressions_in_query_rows} impressions in query rows`, "", "  | Family | Clicks | Impressions | CTR | Position |", "  |---|---:|---:|---:|---:|");
      for (const row of page.families) lines.push(`  | ${row.family} | ${row.clicks} | ${row.impressions} | ${row.ctr_percent === null ? "UNKNOWN" : `${row.ctr_percent}%`} | ${row.average_position ?? "UNKNOWN"} |`);
      lines.push("");
    }
  }
  const fresh = snapshot.gsc.fresh_performance;
  if (fresh?.page_rows?.length) {
    lines.push("", `## Fresh, preliminary (${fresh.period_start} to ${fresh.period_end}; not finalized, will change)`, "", "| Page | Clicks | Impressions | Position |", "|---|---:|---:|---:|");
    for (const row of fresh.page_rows) lines.push(`| ${row.url} | ${row.clicks} | ${row.impressions} | ${row.average_position ?? "UNKNOWN"} |`);
  }
  lines.push(
    "",
    "This public summary intentionally omits credentials, complete raw query exports, and country/device rows.",
    "",
  );
  return lines.join("\n");
}

// Page rows come back sorted by clicks, so a low cap silently drops 0-click pages with many impressions: at 100 the
// 11-26 28-day table lost the San Diego, Orlando, San Antonio and DC family-hotel pages (528/124/112/132 impr. on 11-24;
// Muse 11-27 #3). The API allows 25,000.
export const PAGE_ROW_LIMIT = 1000;

// Query families for the public summary: RE2 regexes on the query text (GSC queries are lowercase); totals only.
export const QUERY_FAMILIES = [
  ["webcam / camera", "cam"],
  ["road conditions / report", "condition|report"],
  ["weather / forecast / snow", "weather|forecast|snow"],
  ["closed / open / closure", "clos|open"],
  ["chains / traction", "chain|traction"],
  ["today / now / current", "today|now|current|live"],
  ["pass / summit / hill (any)", "pass|summit|hill"],
  ["interstate or highway number", "i-?[0-9]|hwy|highway|us ?[0-9]|route"],
];

// Low-CTR pages (OWNER D54 'low-CTR pages', operator 2026-12-26): pages Google already shows near page one whose CTR is
// low, with what people searched there by query family, computed in the runner from the private query x page rows
// (GSC leaves out anonymized queries, so the family counts cover part of each page's impressions). No query text kept.
export const LOW_CTR = { minImpressions: 300, maxPosition: 15, maxCtrPercent: 1.5, maxPages: 10 };
// A query naming no intent word ('bozeman pass', 'i 90 montana'): Google's own weather/map boxes answer many of these.
export const NAME_ONLY = "no intent word (place or road name only)";
const INTENT = QUERY_FAMILIES.filter(([name]) => !/^pass \/|^interstate/.test(name)).map(([, expression]) => new RegExp(expression));

function familyRow(family, rows) {
  const impressions = rows.reduce((total, row) => total + Number(row.impressions ?? 0), 0);
  const clicks = rows.reduce((total, row) => total + Number(row.clicks ?? 0), 0);
  const weighted = rows.reduce((total, row) => total + Number(row.position ?? 0) * Number(row.impressions ?? 0), 0);
  return { family, clicks, impressions, ctr_percent: impressions ? Number((100 * clicks / impressions).toFixed(2)) : null,
    average_position: impressions ? Number((weighted / impressions).toFixed(1)) : null };
}

export function lowCtrPages(pageRows = [], queryRows = [], limits = LOW_CTR) {
  const low = pageRows.filter((row) => row.impressions >= limits.minImpressions && row.average_position !== null
    && row.average_position <= limits.maxPosition && row.ctr_percent !== null && row.ctr_percent < limits.maxCtrPercent)
    .sort((a, b) => b.impressions - a.impressions).slice(0, limits.maxPages);
  return low.map((page) => {
    const rows = queryRows.filter((row) => row.keys?.[1] === page.url).map((row) => ({ ...row, query: String(row.keys?.[0] ?? "") }));
    const families = QUERY_FAMILIES.map(([name, expression]) => familyRow(name, rows.filter((row) => new RegExp(expression).test(row.query))));
    families.push(familyRow(NAME_ONLY, rows.filter((row) => !INTENT.some((re) => re.test(row.query)))));
    const covered = familyRow("all", rows);
    return { url: page.url, clicks: page.clicks, impressions: page.impressions, ctr_percent: page.ctr_percent,
      average_position: page.average_position, impressions_in_query_rows: covered.impressions,
      families: families.filter((row) => row.impressions > 0).sort((a, b) => b.impressions - a.impressions) };
  });
}

export async function collectSnapshot({ credentials, monitor, now = new Date() }) {
  const accessToken = await getAccessToken(credentials);
  const fallbackWindow = performanceWindow(now);
  const probeStart = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() - 7));
  const probePayload = await querySearchAnalytics(accessToken, {
    startDate: isoDate(probeStart),
    endDate: isoDate(now),
    dataState: "all",
    type: "web",
    dimensions: ["date"],
    rowLimit: 10,
  });
  const finalizedThrough = finalizedThroughFromProbe(probePayload, fallbackWindow.endDate);
  const finalizedEnd = new Date(`${finalizedThrough.date}T00:00:00Z`);
  const window = performanceWindow(new Date(finalizedEnd.getTime() + 2 * 86_400_000));
  const aggregatePayload = await querySearchAnalytics(accessToken, {
    ...window,
    dataState: "final",
    type: "web",
    rowLimit: 1,
  });
  const pagePayload = await querySearchAnalytics(accessToken, {
    ...window,
    dataState: "final",
    type: "web",
    dimensions: ["page"],
    rowLimit: PAGE_ROW_LIMIT,
  });
  // Fresh, not finalized: the last 3 days by page (dataState "all"), labelled preliminary, to see new pages early.
  const freshStart = new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate() - 3));
  const freshPayload = await querySearchAnalytics(accessToken, {
    startDate: isoDate(freshStart),
    endDate: isoDate(now),
    dataState: "all",
    type: "web",
    dimensions: ["page"],
    rowLimit: PAGE_ROW_LIMIT,
  });
  // Q38 (webcam-first pass pages): 28-day page totals for queries containing "cam" (webcam, camera, cams). Page-level
  // aggregates only, like page_rows; the queries themselves stay private.
  const webcamPayload = await querySearchAnalytics(accessToken, {
    ...window,
    dataState: "final",
    type: "web",
    dimensions: ["page"],
    dimensionFilterGroups: [{ filters: [{ dimension: "query", operator: "includingRegex", expression: "cam" }] }],
    rowLimit: PAGE_ROW_LIMIT,
  });
  // 15-day review (owner 2026-11-30, run 2026-12-15): daily totals (date rows only) and the previous 28 days' totals, so
  // the trend is visible without a browser; plus totals per query family (regex on the query, no query text kept).
  const dailyPayload = await querySearchAnalytics(accessToken, { ...window, dataState: "final", type: "web", dimensions: ["date"], rowLimit: 100 });
  const prevEnd = new Date(Date.parse(`${window.startDate}T00:00:00Z`) - 86_400_000);
  const prevStart = new Date(prevEnd.getTime() - 27 * 86_400_000);
  const prevPayload = await querySearchAnalytics(accessToken, { startDate: isoDate(prevStart), endDate: isoDate(prevEnd), dataState: "final", type: "web", rowLimit: 1 });
  const families = [];
  for (const [name, expression] of QUERY_FAMILIES) {
    const payload = await querySearchAnalytics(accessToken, { ...window, dataState: "final", type: "web", rowLimit: 1,
      dimensionFilterGroups: [{ filters: [{ dimension: "query", operator: "includingRegex", expression }] }] });
    families.push({ family: name, ...normalizeAggregate(payload.rows?.[0]) });
  }
  const sitemapPayload = await getSitemap(accessToken, monitor.sitemap);
  // 118+ URLs one at a time ran past the 10-minute job limit (11-19, 11-23). Inspect 6 at a time; a URL whose
  // call fails or times out is recorded as UNKNOWN instead of failing the whole snapshot.
  const inspectionRows = new Array(monitor.urls.length);
  let next = 0;
  await Promise.all(Array.from({ length: Math.min(6, monitor.urls.length) }, async () => {
    while (next < monitor.urls.length) {
      const index = next++;
      const url = monitor.urls[index];
      let payload = null;
      try { payload = await inspectUrl(accessToken, url); } catch (error) { console.warn(`inspection failed for ${url}: ${String(error.message).slice(0, 160)}`); }
      inspectionRows[index] = summarizeInspection(url, payload);
    }
  }));

  const aggregate = normalizeAggregate(aggregatePayload.rows?.[0]);
  const counts = sitemapCounts(sitemapPayload);
  const indexed = inspectionRows.filter((item) => item.indexed).length;
  const unknownRows = inspectionRows.filter((item) => item.verdict === "UNKNOWN");
  const notIndexedRows = inspectionRows.filter((item) => !item.indexed && item.verdict !== "UNKNOWN");
  return {
    schema_version: 1,
    site: "conditions-now",
    property,
    visibility: "public-summary",
    collection_mode: "search-console-api-readonly",
    collected_at: now.toISOString(),
    data_through: window.endDate,
    requested_period_end: fallbackWindow.endDate,
    completeness: finalizedThrough.basis === "gsc-first-incomplete-date" ? "finalized" : "finalized-conservative",
    finalization_basis: finalizedThrough.basis,
    gsc: {
      sitemap_status: sitemapStatus(sitemapPayload),
      sitemap_last_read: sitemapPayload.lastDownloaded ?? null,
      sitemap_errors: Number(sitemapPayload.errors ?? 0),
      sitemap_warnings: Number(sitemapPayload.warnings ?? 0),
      ...counts,
      performance: {
        status: "finalized",
        period_start: window.startDate,
        period_end: window.endDate,
        ...aggregate,
        snapshot_date: window.endDate,
        page_rows: normalizePageRows(pagePayload.rows),
      },
      daily: (dailyPayload.rows ?? []).map((row) => ({ date: row.keys?.[0], clicks: Number(row.clicks ?? 0), impressions: Number(row.impressions ?? 0),
        average_position: row.position == null ? null : Number(Number(row.position).toFixed(2)) })),
      previous_period: { period_start: isoDate(prevStart), period_end: isoDate(prevEnd), ...normalizeAggregate(prevPayload.rows?.[0]) },
      query_families: { note: "totals of queries matching each pattern; families overlap; no query text kept", rows: families },
      webcam_queries: {
        status: "finalized",
        filter: "query contains 'cam' (webcam, camera, cams); page totals only",
        period_start: window.startDate,
        period_end: window.endDate,
        page_rows: normalizePageRows(webcamPayload.rows),
      },
      fresh_performance: {
        status: "preliminary",
        period_start: isoDate(freshStart),
        period_end: isoDate(now),
        page_rows: normalizePageRows(freshPayload.rows),
      },
      priority_inspection: {
        inspected: inspectionRows.length,
        indexed,
        not_indexed: notIndexedRows.length,
        not_indexed_urls: notIndexedRows.map((item) => item.url),
        unknown: unknownRows.length,
        unknown_urls: unknownRows.map((item) => item.url),
        indexing_requested: false,
        urls: inspectionRows,
      },
    },
    private_fields_omitted: ["credentials", "complete raw query rows", "country and device rows"],
  };
}

async function main() {
  if (process.argv.includes("--validate-existing")) {
    const monitor = await liveMonitor();
    const allowedUrls = await publicUrlAllowlist(monitor);
    const files = (await readdir(outputDir)).filter((name) => /^\d{4}-\d{2}-\d{2}\.json$/.test(name)).sort();
    for (const name of files) validatePublicSnapshot(JSON.parse(await readFile(join(outputDir, name), "utf8")), allowedUrls);
    console.log(`Validated ${files.length} public GSC snapshot files.`);
    return;
  }
  const rawCredentials = process.env.GSC_SERVICE_ACCOUNT_JSON;
  if (!rawCredentials) throw new Error("GSC_SERVICE_ACCOUNT_JSON is required.");
  const credentials = JSON.parse(rawCredentials);
  if (!credentials.client_email || !credentials.private_key) {
    throw new Error("GSC_SERVICE_ACCOUNT_JSON must contain client_email and private_key.");
  }
  const monitor = await liveMonitor();
  const allowedUrls = await publicUrlAllowlist(monitor);
  const snapshot = keepPublishedPageRows(await collectSnapshot({ credentials, monitor }), allowedUrls);
  const date = snapshot.collected_at.slice(0, 10);
  // Query x page rows for the last 28 finalized days: private only (pushed to the HF dataset by the workflow, never git);
  // in public only as the low-CTR pages' family totals.
  // Rows come back sorted by clicks: a low cap would drop the low-CTR pages' 0-click queries first (API allows 25,000).
  let queryRows = null;
  try {
    const token = await getAccessToken(credentials);
    const q = await querySearchAnalytics(token, { startDate: snapshot.gsc.performance.period_start,
      endDate: snapshot.gsc.performance.period_end, dataState: "final", type: "web", dimensions: ["query", "page"], rowLimit: 25000 });
    queryRows = q.rows ?? [];
  } catch (error) {
    console.warn(`query x page rows unavailable: ${String(error.message).slice(0, 80)}`);
  }
  if (queryRows === null) snapshot.gsc.low_ctr_pages = { note: "query x page rows unavailable this run", pages: [] };
  else snapshot.gsc.low_ctr_pages = { note: `impressions >= ${LOW_CTR.minImpressions}, position <= ${LOW_CTR.maxPosition}, CTR < ${LOW_CTR.maxCtrPercent}%; `
    + `families from ${queryRows.length} query x page rows (GSC omits anonymized queries); families overlap; no query text kept`,
    pages: lowCtrPages(snapshot.gsc.performance.page_rows, queryRows) };
  validatePublicSnapshot(snapshot, allowedUrls);
  if (process.env.GSC_PRIVATE_DIR && queryRows !== null) {
    await writeFile(join(process.env.GSC_PRIVATE_DIR, `${date}-queries.json`), JSON.stringify(queryRows));
    console.log(`Wrote ${queryRows.length} private query rows.`);
  }
  await writeFile(join(outputDir, `${date}.json`), `${JSON.stringify(snapshot, null, 2)}\n`);
  await writeFile(join(outputDir, `${date}.md`), renderMarkdown(snapshot));
  console.log(`Wrote normalized GSC snapshot for ${date} using data through ${snapshot.data_through}.`);
}

if (process.argv[1] && fileURLToPath(import.meta.url) === resolve(process.argv[1])) {
  await main();
}
