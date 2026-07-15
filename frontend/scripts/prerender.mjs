/**
 * Post-build SSG prerender for Places.
 *
 * Runs after `yarn build` (via `postbuild` script) and produces static HTML
 * snapshots of every public route by loading them in a real headless Chrome
 * with the built React SPA. The output HTML contains the fully rendered DOM
 * (with all react-helmet-async meta tags applied and text content in place),
 * so crawlers and social preview bots see the correct content without needing
 * to run JavaScript.
 *
 * Non-goals: this is NOT a full Next.js migration. Dynamic routes still fall
 * back to the SPA index.html if the corresponding pre-rendered file isn't
 * present.
 *
 * Failure mode: if Chrome/Chromium isn't available or the API is unreachable
 * during deploy, we log the error and exit 0 — the build still succeeds with
 * a plain SPA build (better than blocking the deploy). This is intentional.
 */

import express from "express";
import puppeteer from "puppeteer-core";
import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const BUILD_DIR = path.resolve(__dirname, "..", "build");
const BACKEND = process.env.PRERENDER_BACKEND_URL || process.env.REACT_APP_BACKEND_URL || "";
const PUBLIC_SITE_URL = process.env.PUBLIC_SITE_URL || "https://agenciaplaces.com.br";
const PORT = 45871;
const CHROME_EXECUTABLE = process.env.PUPPETEER_EXECUTABLE_PATH
  || "/usr/bin/google-chrome"
  || "/root/bin/chromium"
  || "/usr/bin/chromium";

const STATIC_ROUTES = [
  "/",
  "/sobre",
  "/cases",
  "/insights",
  "/servicos",
  "/carreiras",
  "/contato",
  "/38-anos",
  "/pt-br",
  "/pt-br/sobre",
  "/pt-br/cases",
  "/pt-br/insights",
  "/pt-br/servicos",
  "/pt-br/carreiras",
  "/pt-br/contato",
  "/en",
  "/en/about",
  "/en/cases",
  "/en/services",
  "/en/contact",
  "/es-py",
  "/es-py/sobre",
  "/es-py/casos",
  "/es-py/servicios",
  "/es-py/contacto",
];

/** Fetch dynamic slugs (cases + insights) so their detail pages get prerendered too. */
async function loadDynamicRoutes() {
  if (!BACKEND) return [];
  const routes = [];
  try {
    const cases = await fetch(`${BACKEND}/api/content/cases`).then(r => r.json()).catch(() => []);
    for (const c of Array.isArray(cases) ? cases : []) {
      if (!c?.slug || c.is_hidden) continue;
      routes.push(`/cases/${c.slug}`);
      routes.push(`/pt-br/cases/${c.slug}`);
    }
    const insights = await fetch(`${BACKEND}/api/content/insights`).then(r => r.json()).catch(() => []);
    for (const i of Array.isArray(insights) ? insights : []) {
      if (!i?.slug) continue;
      routes.push(`/insights/${i.slug}`);
      routes.push(`/pt-br/insights/${i.slug}`);
    }
  } catch (e) {
    console.warn("[prerender] dynamic route fetch failed:", e.message);
  }
  return routes;
}

/** Start a small express server that serves the built assets and falls back
    to the ORIGINAL SPA shell (`index.spa.html`) for every SPA route — so that
    Puppeteer always gets a clean shell to boot React into, even after we've
    written prerendered `index.html` files under `build/<route>/`. */
function startStaticServer(shellPath) {
  const app = express();
  app.use(express.static(BUILD_DIR, { index: false, fallthrough: true }));
  app.get(/^\/.*/, (_req, res) => res.sendFile(shellPath));
  return new Promise((resolve) => {
    const srv = app.listen(PORT, "127.0.0.1", () => resolve(srv));
  });
}

async function prerenderOne(browser, route) {
  const page = await browser.newPage();
  await page.setUserAgent("Mozilla/5.0 (compatible; PlacesPrerender/1.0; +https://agenciaplaces.com.br)");
  await page.setViewport({ width: 1280, height: 900 });
  // Block heavy stuff that doesn't help SEO and can hang the prerender:
  // large images, embedded videos, fonts (we already have inlined <text>),
  // TTS/audio API calls fired by CaseDetail on mount. This keeps every page
  // under 5s and network-idle-friendly.
  await page.setRequestInterception(true);
  page.on("request", (req) => {
    const url = req.url();
    const type = req.resourceType();
    if (type === "media" || type === "font" || url.includes("/api/ai/tts/") || url.includes("/api/chatbot/") || url.includes("emergent-main.js")) {
      req.abort();
    } else {
      req.continue();
    }
  });
  const url = `http://127.0.0.1:${PORT}${route}`;
  try {
    await page.goto(url, { waitUntil: "domcontentloaded", timeout: 20000 });
    // Wait for the SPA to actually mount and helmet to write meta tags.
    // We look for any of these markers: <h1>, <SEO>-injected canonical link,
    // or a case/insight article slug in DOM. First one that appears wins.
    await page.waitForFunction(
      () => !!(document.querySelector("h1") || document.querySelector('link[rel="canonical"][data-rh]') || document.querySelector('meta[data-rh][property="og:title"]')),
      { timeout: 15000 }
    ).catch(() => {});
    // Small settle window so late meta tags land.
    await new Promise(r => setTimeout(r, 500));
    let html = await page.content();
    // Ensure absolute canonical/og:url point to the public domain (not localhost).
    html = html.replaceAll(`http://127.0.0.1:${PORT}`, PUBLIC_SITE_URL);
    let outFile;
    if (route === "/") {
      outFile = path.join(BUILD_DIR, "index.html");
    } else {
      const outDir = path.join(BUILD_DIR, route);
      await fs.mkdir(outDir, { recursive: true });
      outFile = path.join(outDir, "index.html");
    }
    await fs.writeFile(outFile, html, "utf8");
    console.log(`  ✓ ${route}  (${(html.length / 1024).toFixed(1)} KB)`);
    return true;
  } catch (e) {
    console.warn(`  ✗ ${route}  →  ${e.message.split("\n")[0].slice(0, 100)}`);
    return false;
  } finally {
    await page.close();
  }
}

async function main() {
  // Guard: if there's no build, nothing to do (a normal dev environment).
  try { await fs.access(path.join(BUILD_DIR, "index.html")); }
  catch { console.log("[prerender] build/ not found — skipping"); return; }

  const dynamicRoutes = await loadDynamicRoutes();
  const ALL_ROUTES = Array.from(new Set([...STATIC_ROUTES, ...dynamicRoutes]));
  console.log(`[prerender] rendering ${ALL_ROUTES.length} routes with headless Chrome…`);

  // Backup the SPA shell so the express fallback always serves a clean root
  // (never one of the prerendered pages we've already written).
  const shellSrc = path.join(BUILD_DIR, "index.html");
  const shellBackup = path.join(BUILD_DIR, "index.spa.html");
  try { await fs.access(shellBackup); }
  catch { await fs.copyFile(shellSrc, shellBackup); }

  const server = await startStaticServer(shellBackup);
  let browser;
  try {
    browser = await puppeteer.launch({
      executablePath: CHROME_EXECUTABLE,
      headless: "new",
      args: ["--no-sandbox", "--disable-setuid-sandbox", "--disable-dev-shm-usage"],
    });
  } catch (e) {
    console.warn(`[prerender] could not launch Chrome (${e.message}) — skipping SSG, plain SPA build kept.`);
    server.close();
    return;
  }

  let ok = 0, fail = 0;
  // Small concurrency for speed but not to exhaust memory.
  const CONCURRENCY = 3;
  for (let i = 0; i < ALL_ROUTES.length; i += CONCURRENCY) {
    const batch = ALL_ROUTES.slice(i, i + CONCURRENCY);
    const results = await Promise.all(batch.map(r => prerenderOne(browser, r)));
    ok += results.filter(Boolean).length;
    fail += results.filter(v => !v).length;
  }

  await browser.close();
  server.close();
  console.log(`[prerender] done — ${ok} succeeded, ${fail} failed.`);
}

main().catch(e => {
  // Never fail the build because of prerender — the SPA still works.
  console.warn("[prerender] fatal:", e.message);
  process.exit(0);
});
