// Runs public/sw.js against fake caches and network, with the hub away.
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

const SOURCE = readFileSync(resolve(__dirname, '../public/sw.js'), 'utf8')
const ORIGIN = 'http://192.168.1.20:8765'

function worker() {
  const handlers = {}
  const stored = new Map() // path -> [response, vary header]
  const cache = {
    put: async (req, res) => stored.set(new URL(req.url ?? req, ORIGIN).pathname, res),
    addAll: async (paths) => paths.forEach((p) => stored.set(p, new Response(`cached ${p}`))),
  }
  const caches = {
    open: async () => cache,
    keys: async () => [],
    // Like the browser: the module script and stylesheet are sent with an Origin header
    // and the cached copies weren't, so `Vary: Origin` only matches with ignoreVary.
    match: async (req, opts = {}) => {
      const hit = stored.get(new URL(req.url ?? req, ORIGIN).pathname)
      const sentOrigin = typeof req !== 'string' && req.mode === 'cors'
      if (hit?.headers.get('vary') === 'Origin' && sentOrigin && !opts.ignoreVary) return undefined
      return hit
    },
  }
  const self = { addEventListener: (type, fn) => (handlers[type] = fn), skipWaiting: async () => {}, clients: { claim: async () => {} } }
  const offline = () => Promise.reject(new TypeError('Failed to fetch'))
  new Function('self', 'caches', 'fetch', 'location', SOURCE)(self, caches, offline, new URL(ORIGIN))
  return { handlers, stored }
}

async function respond(handlers, path, init = {}) {
  let answer = 'not handled'
  const { mode = 'cors', ...rest } = init // pages are 'navigate', which Request() refuses
  const request = new Request(ORIGIN + path, rest)
  Object.defineProperty(request, 'mode', { value: mode })
  handlers.fetch({ request, respondWith: (p) => (answer = p) })
  return answer === 'not handled' ? answer : (await answer)?.text()
}

describe('service worker, with the hub away', () => {
  it('opens the cached page', async () => {
    const { handlers, stored } = worker()
    stored.set('/', new Response('the app', { headers: { vary: 'Origin' } }))
    expect(await respond(handlers, '/', { mode: 'navigate' })).toBe('the app')
  })

  it('serves the built files even though the hub sends Vary: Origin', async () => {
    const { handlers, stored } = worker()
    stored.set('/assets/index-abc.js', new Response('code', { headers: { vary: 'Origin' } }))
    expect(await respond(handlers, '/assets/index-abc.js')).toBe('code')
  })

  it('never answers API requests from the cache', async () => {
    const { handlers } = worker()
    expect(await respond(handlers, '/api/learners')).toBe('not handled')
    expect(await respond(handlers, '/api/lesson/problems/p1/answer', { method: 'POST' })).toBe('not handled')
  })
})
