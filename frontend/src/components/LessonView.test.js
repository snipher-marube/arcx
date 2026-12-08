import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import LessonView from './LessonView.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { nextSkill: vi.fn(), newProblem: vi.fn(), answer: vi.fn(), hints: vi.fn(), explain: vi.fn(), path: vi.fn() },
}))

const LEARNER = { id: 1, public_id: '4f6c1c2e-0000-4000-8000-000000000001', nickname: 'Amani', avatar: 'zebra' }
const skill = (id, name, extra = {}) => ({ skill_id: id, name, grade: 1, status: 'practising', review: false, reason: '', ...extra })
const problem = (id, question, kind = 'add', operands = [3, 4]) => ({ id, skill_id: 'x', kind, question, operands })

async function lesson() {
  const w = mount(LessonView, { props: { learner: LEARNER }, attachTo: document.body })
  await flushPromises()
  return w
}

const pressDigits = async (w, digits) => {
  for (const d of digits) await w.findAll('.pad button').find((b) => b.text() === d).trigger('click')
}
const button = (w, text) => w.findAll('button').find((b) => b.text().includes(text))

beforeEach(() => {
  vi.resetAllMocks()
  api.nextSkill.mockResolvedValue(skill('add-within-10', 'Add within 10'))
  api.newProblem.mockResolvedValue(problem('p1', '3 + 4 = ?'))
  api.hints.mockResolvedValue([{ step: 'nudge', text: 'Start at 4. Count on 3 more.', visual: null, example: null }])
})

describe('LessonView with choices', () => {
  const DAYS_PROBLEM = {
    ...problem('d1', 'Which day comes after Tuesday?', 'day-after', [1]),
    choices: ['Monday', 'Wednesday', 'Friday'],
  }

  it('shows word buttons instead of the number pad, and tries again after a wrong tap', async () => {
    api.newProblem.mockResolvedValue(DAYS_PROBLEM)
    api.answer
      .mockResolvedValueOnce({ correct: false, feedback: 'That day is on the other side.', next_hint: 'picture', attempts: 1 })
      .mockResolvedValueOnce({ correct: true, feedback: 'Well done!', next_hint: null, attempts: 2 })
    const w = await lesson()
    expect(w.find('.pad').exists()).toBe(false)
    expect(w.find('output').exists()).toBe(false)

    await button(w, 'Monday').trigger('click')
    await flushPromises()
    expect(api.answer).toHaveBeenLastCalledWith('d1', 0)
    expect(button(w, 'Monday').classes()).toContain('tried')

    await button(w, 'Wednesday').trigger('click')
    await flushPromises()
    expect(api.answer).toHaveBeenLastCalledWith('d1', 1)
    expect(w.find('output').text()).toBe('Wednesday ✓')
    expect(button(w, 'Next problem')).toBeTruthy()
  })
})

describe('LessonView', () => {
  it('shows the skill and the question', async () => {
    const w = await lesson()
    expect(w.find('.skill').text()).toContain('Add within 10')
    expect(w.find('h1.question').text()).toBe('3 + 4 = ?')
    expect(api.newProblem).toHaveBeenCalledWith('add-within-10', LEARNER.public_id)
  })

  it('says an answer is saved when the tutor is away, and offers the next problem', async () => {
    api.answer.mockResolvedValue({ queued: true })
    const w = await lesson()
    await pressDigits(w, '7')
    await button(w, 'Check').trigger('click')
    await flushPromises()

    const said = w.find('.feedback')
    expect(said.text()).toBe("Saved! We'll check it when the tutor is back.")
    expect(said.classes()).not.toContain('try') // not marked wrong
    expect(w.find('output').text()).toBe('7') // no tick: not checked yet
    expect(button(w, 'Next problem')).toBeTruthy()
  })

  it('praises a right answer and offers the next problem', async () => {
    api.answer.mockResolvedValue({ correct: true, feedback: 'Well done! You worked it out.', next_hint: null, attempts: 1 })
    const w = await lesson()
    await pressDigits(w, '7')
    await button(w, 'Check').trigger('click')
    await flushPromises()

    expect(api.answer).toHaveBeenCalledWith('p1', 7)
    expect(w.find('.feedback.good').text()).toBe('Well done! You worked it out.')
    expect(w.find('output').text()).toContain('✓')
    expect(button(w, 'Next problem')).toBeTruthy()
    expect(w.find('.pad').exists()).toBe(false)
  })

  it('after a wrong answer, clears it and opens hints from the suggested step', async () => {
    api.answer.mockResolvedValue({ correct: false, feedback: 'Not quite yet.', next_hint: 'picture', attempts: 1 })
    const w = await lesson()
    await pressDigits(w, '9')
    await button(w, 'Check').trigger('click')
    await flushPromises()

    expect(w.find('.feedback.try').text()).toBe('Not quite yet.')
    expect(w.find('output').text()).toBe('?')
    await button(w, 'I need a hint').trigger('click')
    await flushPromises()
    expect(api.hints).toHaveBeenCalledWith('p1', 'picture')
    expect(w.text()).toContain('Start at 4. Count on 3 more.')
  })

  it('names the things in a counting question', async () => {
    api.newProblem.mockResolvedValue(problem('p2', 'Count the objects. How many are there?', 'count', [6]))
    const w = await lesson()
    expect(w.find('h1.question').text()).toMatch(/^How many .+ are there\?$/)
    expect(w.findAll('button.thing')).toHaveLength(6)
  })

  it('shows a word problem as a story, and reads it as written', async () => {
    const story = 'Amina has 3 mangoes and gets 4 more. How many mangoes does she have?'
    api.newProblem.mockResolvedValue({ ...problem('p3', story), story: true })
    const w = await lesson()
    const h1 = w.find('h1.question')
    expect(h1.text()).toBe(story)
    expect(h1.classes()).toContain('story')
    expect(h1.attributes('aria-label')).toBe(`Question: ${story}`)
  })

  it('shows a plain sum without the story style', async () => {
    const w = await lesson()
    expect(w.find('h1.question').classes()).not.toContain('story')
  })

  describe('Explain it another way', () => {
    const WRONG = { correct: false, feedback: 'Not quite yet.', misconception: null, next_hint: 'nudge', attempts: 1 }
    async function wrongAnswer(extra = { can_explain: true }) {
      api.newProblem.mockResolvedValue({ ...problem('p1', '3 + 4 = ?'), ...extra })
      api.answer.mockResolvedValue(WRONG)
      const w = await lesson()
      await pressDigits(w, '9')
      await button(w, 'Check').trigger('click')
      await flushPromises()
      return w
    }

    it('is offered after a wrong answer, not before', async () => {
      api.newProblem.mockResolvedValue({ ...problem('p1', '3 + 4 = ?'), can_explain: true })
      const w = await lesson()
      expect(button(w, 'Explain it another way')).toBeUndefined()
      const after = await wrongAnswer()
      expect(button(after, 'Explain it another way')).toBeDefined()
    })

    it('is not offered when the problem cannot be explained', async () => {
      const w = await wrongAnswer({ can_explain: false })
      expect(button(w, 'Explain it another way')).toBeUndefined()
    })

    it('shows a waiting state, then the explanation, once per problem', async () => {
      const scrolled = vi.fn()
      window.HTMLElement.prototype.scrollIntoView = scrolled
      let resolve
      api.explain.mockReturnValue(new Promise((r) => (resolve = r)))
      const w = await wrongAnswer()
      await button(w, 'Explain it another way').trigger('click')
      const waiting = button(w, 'Thinking of another way')
      expect(waiting.attributes('disabled')).toBeDefined()
      expect(waiting.attributes('aria-busy')).toBe('true')

      resolve({ text: 'Hold 4 in your head and count on 3 more.' })
      await flushPromises()
      expect(api.explain).toHaveBeenCalledWith('p1')
      expect(w.find('.explanation p').text()).toBe('Hold 4 in your head and count on 3 more.')
      expect(scrolled).toHaveBeenCalledWith({ block: 'nearest' })
      expect(button(w, 'Explain it another way')).toBeUndefined()
    })

    it('opens the hints when there is no explanation', async () => {
      api.explain.mockResolvedValue({ text: null })
      const w = await wrongAnswer()
      await button(w, 'Explain it another way').trigger('click')
      await flushPromises()
      expect(w.find('.explanation').exists()).toBe(false)
      expect(api.hints).toHaveBeenCalledWith('p1', 'nudge')
      expect(w.find('[aria-live]').text()).toBe("Let's use the hints instead.")
    })

    it('opens the hints when the request fails', async () => {
      api.explain.mockRejectedValue(new Error('offline'))
      const w = await wrongAnswer()
      await button(w, 'Explain it another way').trigger('click')
      await flushPromises()
      expect(api.hints).toHaveBeenCalledWith('p1', 'nudge')
    })
  })

  it('shows "Quick review" for a review, and no "New skill!" when coming back', async () => {
    api.nextSkill
      .mockResolvedValueOnce(skill('add-within-10', 'Add within 10'))
      .mockResolvedValueOnce(skill('count-to-20', 'Count objects to 20', { review: true, status: 'mastered' }))
      .mockResolvedValueOnce(skill('add-within-10', 'Add within 10'))
      .mockResolvedValueOnce(skill('make-10', 'Make 10'))
    api.answer.mockResolvedValue({ correct: true, feedback: 'Well done!', next_hint: null, attempts: 1 })
    const w = await lesson()

    const solveAndNext = async () => {
      await pressDigits(w, '7')
      await button(w, 'Check').trigger('click')
      await flushPromises()
      await button(w, 'Next problem').trigger('click')
      await flushPromises()
    }

    await solveAndNext()
    expect(w.find('.review-badge').exists()).toBe(true)
    await solveAndNext()
    expect(w.find('.review-badge').exists()).toBe(false)
    expect(w.find('.new-skill').exists()).toBe(false) // back to the same skill
    await solveAndNext()
    expect(w.find('.new-skill').text()).toBe('New skill!')
  })

  it('celebrates when every skill is mastered', async () => {
    api.nextSkill.mockResolvedValue({ skill_id: null, name: null, grade: null, status: null, review: false, reason: 'Every skill is mastered. Well done!' })
    const w = await lesson()
    expect(w.find('.done').text()).toContain('Every skill is mastered')
  })

  it('shows an error with a way to try again', async () => {
    api.nextSkill.mockRejectedValueOnce(new Error("Can't reach the tutor."))
    const w = await lesson()
    expect(w.find('[role="alert"]').text()).toContain("Can't reach the tutor.")
    await button(w, 'Try again').trigger('click')
    await flushPromises()
    expect(w.find('h1.question').text()).toBe('3 + 4 = ?')
  })
})

describe('LessonView "My path"', () => {
  it('opens the path and comes back to the same problem', async () => {
    api.path.mockResolvedValue({ skills: [{ id: 'add-within-10', name: 'Add within 10', grade: 1, substrand: 'addition', status: 'practising' }], working_on: 'add-within-10' })
    const w = await lesson()
    await pressDigits(w, '7')
    await button(w, 'My path').trigger('click')
    await flushPromises()
    expect(w.find('.skill-path').exists()).toBe(true)
    expect(w.find('.lesson').isVisible()).toBe(false)
    await button(w, 'Back to my lesson').trigger('click')
    expect(w.find('.skill-path').exists()).toBe(false)
    expect(w.find('.lesson').isVisible()).toBe(true)
    expect(api.newProblem).toHaveBeenCalledTimes(1) // still the same problem
    expect(w.find('.answer').text()).toContain('7')
  })
})

describe('LessonView "Ask a question"', () => {
  it('opens the question screen and comes back to the same problem', async () => {
    const w = await lesson()
    await pressDigits(w, '7')
    await button(w, 'Ask a question').trigger('click')
    expect(w.find('.ask').exists()).toBe(true)
    expect(w.find('.lesson').isVisible()).toBe(false)
    await button(w, 'Back to my lesson').trigger('click')
    expect(w.find('.ask').exists()).toBe(false)
    expect(api.newProblem).toHaveBeenCalledTimes(1)
    expect(w.find('.answer').text()).toContain('7')
  })
})

describe('LessonView celebration', () => {
  const pathWith = (status) => ({
    skills: [{ id: 'add-within-10', name: 'Add within 10', grade: 1, substrand: 'addition', status }],
    working_on: 'make-10',
  })
  const solveAndNext = async (w) => {
    await pressDigits(w, '7')
    await button(w, 'Check').trigger('click')
    await flushPromises()
    await button(w, 'Next problem').trigger('click')
    await flushPromises()
  }

  it('celebrates a skill once it is learned, then moves on to the new skill', async () => {
    api.nextSkill
      .mockResolvedValueOnce(skill('add-within-10', 'Add within 10'))
      .mockResolvedValue(skill('make-10', 'Make 10'))
    api.answer.mockResolvedValue({ correct: true, feedback: 'Well done!', next_hint: null, attempts: 1 })
    api.path.mockResolvedValue(pathWith('mastered'))
    const w = await lesson()

    await solveAndNext(w)
    expect(w.find('.celebrate h1').text()).toBe('You learned Add within 10!')
    expect(api.newProblem).toHaveBeenCalledTimes(1) // the next problem waits

    await button(w, 'Keep going').trigger('click')
    await flushPromises()
    expect(w.find('.celebrate').exists()).toBe(false)
    expect(w.find('.new-skill').text()).toBe('New skill!')
    expect(api.path).toHaveBeenCalledTimes(1) // celebrated once
  })

  it('opens the path from the celebration', async () => {
    api.nextSkill
      .mockResolvedValueOnce(skill('add-within-10', 'Add within 10'))
      .mockResolvedValue(skill('make-10', 'Make 10'))
    api.answer.mockResolvedValue({ correct: true, feedback: 'Well done!', next_hint: null, attempts: 1 })
    api.path.mockResolvedValue(pathWith('mastered'))
    const w = await lesson()
    await solveAndNext(w)
    await button(w, 'See my path').trigger('click')
    await flushPromises()
    expect(w.find('.skill-path').exists()).toBe(true)
  })

  it('does not celebrate a quick review, when the skill is not learned yet', async () => {
    api.nextSkill
      .mockResolvedValueOnce(skill('add-within-10', 'Add within 10'))
      .mockResolvedValue(skill('count-to-20', 'Count objects to 20', { review: true, status: 'mastered' }))
    api.answer.mockResolvedValue({ correct: true, feedback: 'Well done!', next_hint: null, attempts: 1 })
    api.path.mockResolvedValue(pathWith('practising'))
    const w = await lesson()
    await solveAndNext(w)
    expect(w.find('.celebrate').exists()).toBe(false)
    expect(w.find('.review-badge').exists()).toBe(true)
  })
})
