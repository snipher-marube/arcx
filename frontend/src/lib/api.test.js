import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, grownUps } from './api.js'

function respond(status, body) {
  const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status }))
  vi.stubGlobal('fetch', fetch)
  return fetch
}

afterEach(() => {
  vi.unstubAllGlobals()
  sessionStorage.clear()
})

describe('grown-ups token', () => {
  it('is kept after unlocking and sent with later requests', async () => {
    respond(200, { token: 'abc', expires_in: 60 })
    await api.unlockHub('0123')
    expect(grownUps.token).toBe('abc')
    const fetch = respond(200, {})
    await api.overview()
    expect(fetch.mock.calls[0][1].headers.Authorization).toBe('Bearer abc')
  })

  it('is not sent before unlocking', async () => {
    const fetch = respond(200, [])
    await api.listLearners()
    expect(fetch.mock.calls[0][1].headers.Authorization).toBeUndefined()
  })

  it('is forgotten when the hub refuses it', async () => {
    grownUps.token = 'old'
    respond(401, { detail: 'Ask a teacher or parent to type the grown-ups PIN.' })
    await expect(api.overview()).rejects.toMatchObject({ status: 401 })
    expect(grownUps.token).toBeNull()
  })
})
