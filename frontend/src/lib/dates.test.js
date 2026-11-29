import { describe, expect, it } from 'vitest'
import { lastPractised } from './dates.js'

describe('lastPractised', () => {
  const now = new Date(2026, 10, 29, 15, 0)
  it.each([
    [null, 'Not practised yet.'],
    [new Date(2026, 10, 29, 8, 0).toISOString(), 'Last practised today.'],
    [new Date(2026, 10, 28, 23, 0).toISOString(), 'Last practised yesterday.'],
    [new Date(2026, 10, 25, 9, 0).toISOString(), 'Last practised 4 days ago.'],
  ])('%s → %s', (iso, text) => {
    expect(lastPractised(iso, now)).toBe(text)
  })
})
