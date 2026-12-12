import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { sendOutbox } from '../lib/api.js'
import { homePractice } from '../lib/homePractice.js'
import HomePractice from './HomePractice.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  sendOutbox: vi.fn(),
}))

const HINTS = [
  { step: 'nudge', text: 'Count on from the bigger number.', visual: null, example: null },
  { step: 'picture', text: 'Look at the dots.', visual: null, example: null },
]
const BATCH = {
  name: 'Add within 10',
  problems: [
    { id: 'a', skill_id: 'add-within-10', kind: 'add', question: '2 + 3 = ?', operands: [2, 3], choices: [], answer: 5, hints: HINTS },
    { id: 'b', skill_id: 'add-within-10', kind: 'add', question: '4 + 3 = ?', operands: [4, 3], choices: [], answer: 7, hints: HINTS },
  ],
}

async function practise() {
  const w = mount(HomePractice)
  await flushPromises()
  return w
}
async function type(w, digits) {
  for (const d of digits) await w.findAll('button').find((b) => b.text() === d).trigger('click')
  await w.findAll('button').find((b) => b.text() === 'Check').trigger('click')
}

beforeEach(() => homePractice.save({ public_id: 'p-1', nickname: 'Amani', avatar: 'zebra' }, BATCH))
afterEach(() => {
  localStorage.clear()
  vi.resetAllMocks()
})

describe('HomePractice', () => {
  it('checks answers on the phone and queues every try for the hub', async () => {
    const w = await practise()
    expect(w.text()).toContain('Amani')
    expect(w.find('.question').text()).toBe('2 + 3 = ?')
    expect(w.text()).toContain('2 problems left')
    await type(w, '4')
    expect(w.find('.feedback').text()).toBe('Not yet. Try again.')
    await type(w, '5')
    expect(w.find('.feedback').text()).toBe('Well done!')
    expect(JSON.parse(localStorage.getItem('arcx-outbox')).map((q) => q.body.answer)).toEqual([4, 5])
    expect(sendOutbox).toHaveBeenCalledTimes(2)
    await w.findAll('button').find((b) => b.text().startsWith('Next')).trigger('click')
    expect(w.find('.question').text()).toBe('4 + 3 = ?')
  })

  it('gives the hints from the batch, with no hub', async () => {
    const w = await practise()
    await w.findAll('button').find((b) => b.text().includes('I need a hint')).trigger('click')
    await flushPromises()
    expect(w.text()).toContain('Count on from the bigger number.')
  })

  it('says the answers go to school, and forgets the batch when finished', async () => {
    homePractice.solved('a')
    homePractice.solved('b')
    const w = await practise()
    expect(w.text()).toContain('All done!')
    expect(w.text()).toContain('next time this phone is at school')
    await w.findAll('button').find((b) => b.text() === 'Finish').trigger('click')
    expect(homePractice.get()).toBeNull()
    expect(w.emitted('done')).toHaveLength(1)
  })

  it('picks up where the child stopped', async () => {
    homePractice.solved('a')
    const w = await practise()
    expect(w.find('.question').text()).toBe('4 + 3 = ?')
    expect(w.text()).toContain('1 problem left')
  })
})
