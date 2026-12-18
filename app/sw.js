// Service worker for the installed (web app) form of the screen.
// Always fetch the newest copy when there is a connection, and fall back to
// the last copy fetched when there is not, so the app opens offline too.
const CACHE = 'autooptics-v1';
const SHELL = ['./', 'index.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png'];

self.addEventListener('install', event => {
  self.skipWaiting();
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(SHELL)).catch(() => {}));
});
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));

self.addEventListener('fetch', event => {
  const request = event.request;
  if (request.method !== 'GET' || new URL(request.url).origin !== self.location.origin) return;
  const key = request.url.split('?')[0];
  event.respondWith(
    fetch(request.url, { cache: 'no-store' })
      .then(response => {
        if (response.ok) {
          const copy = response.clone();
          caches.open(CACHE).then(cache => cache.put(key, copy));
        }
        return response;
      })
      .catch(async () => {
        const hit = await caches.match(key);
        if (hit) return hit;
        // Opening the app offline: any page address gets the cached screen.
        if (request.mode === 'navigate') {
          return (await caches.match('index.html')) || (await caches.match('./')) || Response.error();
        }
        return Response.error();
      })
  );
});
