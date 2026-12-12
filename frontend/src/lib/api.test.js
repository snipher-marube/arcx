import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, grownUps, learnerSignIn, sendOutbox } from './api.js'

function respond(status, body) {
  const fetch = vi.fn().mockResolvedValue(new Response(JSON.stringify(body), { status }))
  vi.stubGlobal('fetch', fetch)
  return fetch
}

afterEach(() => {
  vi.unstubAllGlobals()
  grownUps.signOut()
  learnerSignIn.signOut()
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

  it('sends the learner\'s own sign-in when no grown-up is signed in', async () => {
    respond(200, { token: 'learner.p-1.9.sig', expires_in: 60 })
    await api.learnerSignIn('p-1', ['sun', 'fish', 'car'])
    const fetch = respond(200, {})
    await api.path('p-1')
    expect(fetch.mock.calls[0][1].headers.Authorization).toBe('Bearer learner.p-1.9.sig')
    respond(401, { detail: 'Tap your card and your secret pictures first.' })
    await expect(api.path('p-1')).rejects.toMatchObject({ status: 401 })
    expect(learnerSignIn.token).toBeNull()
  })

  it('is forgotten when the hub refuses it', async () => {
    grownUps.token = 'old'
    respond(401, { detail: 'Ask a teacher or parent to type the grown-ups PIN.' })
    await expect(api.overview()).rejects.toMatchObject({ status: 401 })
    expect(grownUps.token).toBeNull()
  })
})

describe('answers', () => {
  it('carry this device, session and the next seq', async () => {
    const fetch = respond(200, {})
    await api.answer('p1', 7)
    await api.answerPlacement(3, 'p2', 4)
    const [lesson, placement] = fetch.mock.calls.map(([, init]) => JSON.parse(init.body))
    expect(lesson).toMatchObject({ answer: 7, seq: expect.any(Number) })
    expect(placement).toMatchObject({ problem_id: 'p2', answer: 4, seq: lesson.seq + 1 })
    expect(placement.device_id).toBe(lesson.device_id)
  })
})

describe('lesson answers without the hub', () => {
  afterEach(() => localStorage.removeItem('arcx-outbox'))

  it('wait in the outbox and are sent, with the same seq, when it is back', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
    expect(await api.answer('p1', 7)).toEqual({ queued: true })
    const queued = JSON.parse(localStorage.getItem('arcx-outbox'))
    expect(queued).toHaveLength(1)
    const fetch = respond(200, {})
    expect(await sendOutbox()).toBe(1)
    const sent = JSON.parse(fetch.mock.calls[0][1].body)
    expect(fetch.mock.calls[0][0]).toBe('/api/lesson/problems/p1/answer')
    expect(sent).toEqual(queued[0].body)
    expect(localStorage.getItem('arcx-outbox')).toBeNull()
  })

  it('are not queued when the hub answers with an error', async () => {
    respond(404, { detail: 'Problem not found' })
    await expect(api.answer('p1', 7)).rejects.toMatchObject({ status: 404 })
    expect(localStorage.getItem('arcx-outbox')).toBeNull()
  })
})

describe('pack upload', () => {
  it('sends the file as a form, letting the browser set the Content-Type', async () => {
    const fetch = respond(201, { kind: 'content', pack: {} })
    const file = new File(['zip'], 'kenya.arcxpack')
    await api.uploadPack(file)
    const [url, options] = fetch.mock.calls[0]
    expect(url).toBe('/api/packs')
    expect(options.headers['Content-Type']).toBeUndefined()
    expect(options.body).toBeInstanceOf(FormData)
    expect(options.body.get('file').name).toBe('kenya.arcxpack')
  })
})
