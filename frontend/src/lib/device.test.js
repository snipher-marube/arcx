import { afterEach, describe, expect, it } from 'vitest'
import { attemptSource, uuid4 } from './device.js'

const UUID4 = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/

afterEach(() => localStorage.clear())

describe('device', () => {
  it('makes version 4 UUIDs without crypto.randomUUID', () => {
    const ids = new Set(Array.from({ length: 200 }, uuid4))
    expect(ids.size).toBe(200)
    for (const id of ids) expect(id).toMatch(UUID4)
  })

  it('keeps one device id and session, and counts answers up', () => {
    const first = attemptSource()
    const second = attemptSource()
    expect(first.device_id).toMatch(UUID4)
    expect(second.device_id).toBe(first.device_id)
    expect(second.session_id).toBe(first.session_id)
    expect([first.seq, second.seq]).toEqual([1, 2])
  })

  it('keeps counting from where this browser stopped', () => {
    localStorage.setItem('arcx-seq', '41')
    expect(attemptSource().seq).toBe(42)
  })
})
