import { afterEach, describe, expect, it } from 'vitest'
import { homePractice } from './homePractice.js'

const AMANI = { public_id: 'p-1', nickname: 'Amani', avatar: 'zebra', pictures: ['sun', 'cup', 'car'] }
const BATCH = { name: 'Add within 10', problems: [{ id: 'a', answer: 5 }, { id: 'b', answer: 7 }] }

afterEach(() => localStorage.clear())

describe('homePractice', () => {
  it('keeps the batch on this phone, without the learner\'s secrets', () => {
    homePractice.save(AMANI, BATCH)
    const kept = homePractice.get()
    expect(kept.learner).toEqual({ public_id: 'p-1', nickname: 'Amani', avatar: 'zebra' })
    expect(kept.problems).toHaveLength(2)
    expect(kept.done).toEqual([])
  })

  it('queues each answer for the hub, with this device, the next seq and when it was given', () => {
    homePractice.save(AMANI, BATCH)
    homePractice.answer(BATCH.problems[0], 4)
    homePractice.answer(BATCH.problems[0], 5)
    const queued = JSON.parse(localStorage.getItem('arcx-outbox'))
    expect(queued.map((q) => q.path)).toEqual(['/lesson/problems/a/answer', '/lesson/problems/a/answer'])
    const [first, second] = queued.map((q) => q.body)
    expect(first.answer).toBe(4)
    expect(second.seq).toBe(first.seq + 1)
    expect(first.device_id).toBe(second.device_id)
    expect(Date.parse(first.answered_at)).not.toBeNaN()
  })

  it('remembers what is done, and forgets the batch when finished', () => {
    homePractice.save(AMANI, BATCH)
    homePractice.solved('a')
    homePractice.solved('a')
    expect(homePractice.get().done).toEqual(['a'])
    homePractice.clear()
    expect(homePractice.get()).toBeNull()
  })
})
