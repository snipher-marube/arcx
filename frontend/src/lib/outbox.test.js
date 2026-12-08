import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError } from './api.js'
import { enqueue, flush, pending } from './outbox.js'

afterEach(() => localStorage.clear())

const offline = () => Promise.reject(new ApiError(0, "Can't reach the tutor."))

describe('outbox', () => {
  it('sends waiting answers in order and empties', async () => {
    enqueue('/a', { seq: 1 })
    enqueue('/b', { seq: 2 })
    const send = vi.fn().mockResolvedValue({})
    expect(await flush(send)).toBe(2)
    expect(send.mock.calls).toEqual([['/a', { seq: 1 }], ['/b', { seq: 2 }]])
    expect(pending()).toBe(0)
  })

  it('keeps everything, in order, while the hub is away', async () => {
    enqueue('/a', { seq: 1 })
    enqueue('/b', { seq: 2 })
    const send = vi.fn(offline)
    expect(await flush(send)).toBe(0)
    expect(send).toHaveBeenCalledTimes(1) // stops at the first: order matters
    expect(pending()).toBe(2)
  })

  it('stops at a struggling hub and carries on from there later', async () => {
    enqueue('/a', {})
    enqueue('/b', {})
    const send = vi.fn().mockResolvedValueOnce({}).mockRejectedValueOnce(new ApiError(503))
    expect(await flush(send)).toBe(1)
    expect(pending()).toBe(1)
    send.mockResolvedValue({})
    expect(await flush(send)).toBe(1)
    expect(send.mock.calls.map(([path]) => path)).toEqual(['/a', '/b', '/b'])
  })

  it('counts "already saved" as delivered, and drops answers that can never be saved', async () => {
    enqueue('/a', {})
    enqueue('/b', {})
    const send = vi
      .fn()
      .mockRejectedValueOnce(new ApiError(409, 'This answer was already saved.'))
      .mockRejectedValueOnce(new ApiError(404, 'Problem not found'))
    expect(await flush(send)).toBe(2)
    expect(pending()).toBe(0)
  })

  it('sends each answer once even when asked to flush twice at the same time', async () => {
    enqueue('/a', {})
    const send = vi.fn().mockResolvedValue({})
    await Promise.all([flush(send), flush(send)])
    expect(send).toHaveBeenCalledTimes(1)
  })

  it('survives a broken stored value', () => {
    localStorage.setItem('arcx-outbox', 'not json')
    expect(pending()).toBe(0)
  })
})
