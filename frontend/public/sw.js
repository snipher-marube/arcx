// Keeps the app itself on the device, so it opens even when the hub can't be reached.
// Answers given then wait in the outbox (src/lib/outbox.js). Hand-written on purpose:
// small, no build plugin. Browsers only run it over https or on localhost.
//
// - Install: cache the page and every built file it names (assets/ have hashed names).
// - Pages: network first, so an update shows at once; the cached page when offline.
// - Built files, icons and recordings: cache first (a new build has new names).
// - Recordings' manifests (/audio/<lang>/manifest.json): network first.
// - /api and /health: never cached. Answers must reach the hub.

const CACHE = 'arcx-app-v2' // a new name when icons change: they're cached first
// FastAPI's CORS middleware sends `Vary: Origin`, and the app's module script and
// stylesheet are fetched with an Origin header, so matches must ignore Vary. Safe:
// every cached file is same-origin and the same for everyone.
const MATCH = { ignoreVary: true }
const SHELL = ['/', '/manifest.webmanifest', '/favicon.png', '/icon-192.png', '/icon-512.png']

self.addEventListener('install', (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(CACHE)
      const page = await fetch('/', { cache: 'no-store' })
      const assets = [...(await page.clone().text()).matchAll(/\/assets\/[^"')\s]+/g)].map(
        (m) => m[0],
      )
      await cache.put('/', page)
      await cache.addAll([...new Set([...SHELL.slice(1), ...assets])])
      await self.skipWaiting()
    })(),
  )
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      for (const name of await caches.keys()) if (name !== CACHE) await caches.delete(name)
      await self.clients.claim()
    })(),
  )
})

self.addEventListener('fetch', (event) => {
  const url = new URL(event.request.url)
  if (event.request.method !== 'GET' || url.origin !== location.origin) return
  if (url.pathname.startsWith('/api/') || url.pathname === '/health') return

  // The recordings' list changes when recordings are added: network first, like pages.
  if (url.pathname.startsWith('/audio/') && url.pathname.endsWith('/manifest.json')) {
    event.respondWith(
      fetch(event.request)
        .then((res) => {
          const copy = res.clone()
          if (res.ok) caches.open(CACHE).then((cache) => cache.put(event.request, copy))
          return res
        })
        .catch(() => caches.match(event.request, MATCH)),
    )
    return
  }

  if (event.request.mode === 'navigate') {
    event.respondWith(
      fetch(event.request)
        .then((res) => {
          const copy = res.clone()
          caches.open(CACHE).then((cache) => cache.put('/', copy))
          return res
        })
        .catch(() => caches.match('/', MATCH)),
    )
    return
  }
  event.respondWith(
    caches.match(event.request, MATCH).then(
      (hit) =>
        hit ??
        fetch(event.request).then((res) => {
          if (res.ok) {
            const copy = res.clone()
            caches.open(CACHE).then((cache) => cache.put(event.request, copy))
          }
          return res
        }),
    ),
  )
})
