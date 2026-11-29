const root = new URL(self.registration.scope);
const prefix = `gongcai:${root.pathname}:`;
const cacheName = prefix + 'edf279f344f26b00';
const home = new URL('index.html', root).href;
const index = new URL('offline-assets.json', root).href;
const core = [
  'index.html', 'manifest.webmanifest', 'offline.js', 'offline-assets.json',
  'icons/materials-192.png', 'icons/materials-512.png', 'figures/cover.webp',
].map(path => new URL(path, root).href);
const figures = new URL('figures/', root).pathname;

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(cacheName);
    await cache.addAll(core.map(url => new Request(url, {cache: 'reload'})));
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter(name => name.startsWith(prefix) && name !== cacheName)
      .map(name => caches.delete(name)));
    await self.clients.claim();
  })());
});

async function openHome(request) {
  const cache = await caches.open(cacheName);
  const update = fetch(request, {cache: 'no-cache'}).catch(() => null);
  const fallback = await cache.match(home);
  const timeout = new Promise(resolve => setTimeout(() => resolve(null), 3000));
  const response = await Promise.race([update, timeout]);
  return (response?.ok && response) || fallback || Response.error();
}

async function getAsset(request) {
  const cache = await caches.open(cacheName);
  const saved = await cache.match(request);
  if (saved) return saved;
  const response = await fetch(request);
  if (response.ok) await cache.put(request, response.clone()).catch(() => {});
  return response;
}

self.addEventListener('fetch', event => {
  const {request} = event;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== root.origin) return;
  if (request.mode === 'navigate' && (url.pathname === root.pathname || url.pathname === new URL(home).pathname)) {
    event.respondWith(openHome(request));
  } else if (core.includes(url.href) || url.pathname.startsWith(figures)) {
    event.respondWith(getAsset(request));
  }
});

async function downloadFigures(port) {
  try {
    const cache = await caches.open(cacheName);
    const paths = await (await cache.match(index)).json();
    const pending = paths.map(path => new URL(path, root).href);
    let loaded = 0;
    let failed = false;
    async function download() {
      while (pending.length && !failed) {
        const url = pending.pop();
        try {
          if (!await cache.match(url)) {
            const response = await fetch(url);
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            await cache.put(url, response);
          }
          loaded++;
          if (loaded % 10 === 0 || loaded === paths.length) {
            port.postMessage({state: 'progress', loaded, total: paths.length});
          }
        } catch {
          failed = true;
        }
      }
    }
    await Promise.all(Array.from({length: 6}, download));
    port.postMessage({state: failed ? 'error' : 'ready'});
  } catch {
    port.postMessage({state: 'error'});
  }
}

self.addEventListener('message', event => {
  if (event.data === 'download-offline' && event.ports[0]) {
    event.waitUntil(downloadFigures(event.ports[0]));
  }
});
