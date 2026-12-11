import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import AssessmentView from './AssessmentView.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { answerAssessment: vi.fn() },
}))

const LEARNER = { id: 3, public_id: '4f6c1c2e-0000-4000-8000-000000000003', nickname: 'Zawadi', avatar: 'hippo' }
const item = (position, subtask, values, choices = [], answered = false) => ({
  position,
  subtask,
  values,
  choices,
  answered,
})
const ITEMS = [
  item(1, 'number-identification', [12], [21, 12, 2]),
  item(2, 'quantity-discrimination', [6, 9], [6, 9]),
  item(3, 'missing-number', [2, 3, null, 5]),
  item(4, 'subtraction', [9, 4]),
]
// The API always sends every question; the first `n` are already answered.
const from = (n) => ITEMS.map((i, k) => ({ ...i, answered: k < n }))
const thanks = (finished = false) => ({ message: 'Thank you.', answered: 1, total: 4, finished })

const button = (w, text) => w.findAll('button').find((b) => b.text().includes(text))
async function mountAt(items = ITEMS) {
  const w = mount(AssessmentView, { props: { learner: LEARNER, assessment: { id: 5, items } } })
  await button(w, "Let's start").trigger('click')
  return w
}
const type = async (w, digits) => {
  for (const d of digits) await w.findAll('.pad button').find((b) => b.text() === d).trigger('click')
  await button(w, 'Check').trigger('click')
  await flushPromises()
}

describe('AssessmentView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.answerAssessment.mockResolvedValue(thanks())
  })

  it('sends the tapped number, not its position, and never says right or wrong', async () => {
    const w = await mountAt()
    // No voice in tests: the number to find is shown for a grown-up to read out.
    expect(w.find('.shown').text()).toBe('12')
    await w.findAll('.choices button')[1].trigger('click')
    await flushPromises()
    expect(api.answerAssessment).toHaveBeenCalledWith(5, 1, 12)
    expect(w.find('.thanks').text()).toBe('Thank you.')
    expect(w.text()).not.toMatch(/right|wrong|correct/i)
    expect(w.find('.question').text()).toBe('Which number is more?')
  })

  it('shows the counting pattern with its gap and a sum, answered on the number pad', async () => {
    const w = await mountAt(from(2))
    expect(w.find('.question').text()).toBe('2, 3, __, 5')
    await type(w, '4')
    expect(api.answerAssessment).toHaveBeenLastCalledWith(5, 3, 4)
    expect(w.find('.question').text()).toBe('9 - 4 = ?')
    expect(w.find('.count').text()).toBe('Question 4 of 4')
  })

  it('carries on from the first unanswered question', async () => {
    const w = await mountAt(from(3))
    expect(w.find('.question').text()).toBe('9 - 4 = ?')
  })

  it('thanks the child at the end and goes on to learning', async () => {
    api.answerAssessment.mockResolvedValue(thanks(true))
    const w = await mountAt(from(3))
    await type(w, '5')
    expect(w.find('.done h1').text()).toBe('All done, Zawadi! Thank you.')
    await button(w, 'Start learning').trigger('click')
    expect(w.emitted('done')).toHaveLength(1)
  })

  it('shows an error and lets the child try the same answer again', async () => {
    api.answerAssessment.mockRejectedValueOnce(new Error("Can't reach the tutor."))
    const w = await mountAt(from(3))
    await type(w, '5')
    expect(w.find('[role="alert"]').text()).toContain("Can't reach the tutor.")
    await button(w, 'Try again').trigger('click')
    await flushPromises()
    expect(api.answerAssessment).toHaveBeenLastCalledWith(5, 4, 5)
  })
})
