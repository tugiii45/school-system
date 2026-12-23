// The service worker: it keeps a copy of the app on the device so that it opens without
// internet. It never touches the school's data. That is handled in src/offline.ts.

const CACHE = "school-app";

// Saves the page and the files it needs, and removes those of older versions.
async function saveApp() {
  const page = await fetch("/", { cache: "no-store" });
  if (!page.ok) return;
  const html = await page.clone().text();
  const files = [...html.matchAll(/(?:src|href)="(\/[^"/][^"]*)"/g)].map((m) => m[1]);
  const cache = await caches.open(CACHE);
  await cache.addAll(files);
  await cache.put("/", page);
  for (const request of await cache.keys()) {
    const path = new URL(request.url).pathname;
    if (path !== "/" && !files.includes(path)) await cache.delete(request);
  }
}

self.addEventListener("install", (event) => {
  event.waitUntil(saveApp().then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== location.origin) return;
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/admin")) return;

  if (request.mode === "navigate") {
    // Use the newest version, or the saved copy if there is no answer in 5 seconds.
    const newest = fetch(request);
    event.waitUntil(newest.then(saveApp).catch(() => undefined));
    const tooSlow = new Promise((_, reject) => setTimeout(reject, 5000));
    event.respondWith(
      Promise.race([newest, tooSlow]).catch(async () => (await caches.match("/", { ignoreVary: true })) ?? newest),
    );
    return;
  }
  // ignoreVary: servers label files "Vary: Origin", which would hide the saved copy.
  event.respondWith(
    caches.match(request, { ignoreVary: true }).then((saved) => saved ?? fetch(request)),
  );
});
