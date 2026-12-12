import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const appRoot = new URL("../src/app/", import.meta.url);

function findPageFiles(directory) {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const path = join(directory, entry.name);
    return entry.isDirectory()
      ? findPageFiles(path)
      : entry.name === "page.tsx"
        ? [path]
        : [];
  });
}

test("all application pages opt out of instant-navigation validation", () => {
  const pages = findPageFiles(fileURLToPath(appRoot));
  assert.ok(pages.length >= 12);
  for (const path of pages) {
    const source = readFileSync(path, "utf8");
    assert.match(
      source,
      /export const instant = false;/,
      `${path} must explicitly disable instant-navigation validation`,
    );
  }
});

test("application navigation includes the split intelligence routes", () => {
  const source = readFileSync(
    new URL("../src/components/dashboard/dashboard-shell.tsx", import.meta.url),
    "utf8",
  );
  for (const route of [
    "/watchtower",
    "/onchain-scanner",
    "/mint-inspector",
    "/holder-intelligence",
    "/sentinel",
    "/alerts",
    "/investigations",
    "/threat-intelligence",
    "/watchlists",
    "/settings",
  ]) {
    assert.match(source, new RegExp(`href: "${route}"`));
  }
});

test("shell layout uses one main landmark and explicit smooth scrolling", () => {
  const layout = readFileSync(
    new URL("../src/app/layout.tsx", import.meta.url),
    "utf8",
  );
  const demo = readFileSync(
    new URL(
      "../src/components/demo/demo-mode-workspace.tsx",
      import.meta.url,
    ),
    "utf8",
  );
  assert.match(layout, /data-scroll-behavior="smooth"/);
  assert.doesNotMatch(demo, /<main\b/);
});

test("responsive shell uses a full sidebar, tablet rail, and mobile app bar", () => {
  const shell = readFileSync(
    new URL("../src/components/dashboard/dashboard-shell.tsx", import.meta.url),
    "utf8",
  );
  const styles = readFileSync(
    new URL("../src/app/globals.css", import.meta.url),
    "utf8",
  );

  assert.match(shell, /sentinel-sidebar/);
  assert.match(shell, /sentinel-mobile-bar/);
  assert.match(shell, /sentinel-mobile-bottom/);
  assert.match(shell, /aria-current=\{moreActive \? "page" : undefined\}/);
  assert.match(styles, /@media \(min-width: 768px\)/);
  assert.match(styles, /@media \(min-width: 1280px\)/);
  assert.match(styles, /@media \(max-width: 767px\)/);
  assert.match(styles, /--sentinel-accent: #74c4e5/);
  assert.match(styles, /--sentinel-border-subtle: #222a37/);
});
