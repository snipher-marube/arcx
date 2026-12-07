import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import TeachView from './TeachView.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: {
    skills: vi.fn(),
    newProblem: vi.fn(),
    mistakes: vi.fn(),
    solution: vi.fn(),
    hints: vi.fn(),
    worksheet: vi.fn(),
  },
}))

const skill = (id, name, grade, requires = [], has_problems = true) => ({
  id,
  name,
  grade,
  requires,
  has_problems,
})
const SKILLS = [
  skill('add-within-10', 'Add within 10', 1),
  skill('add-within-20', 'Add within 20', 1, ['add-within-10']),
  skill('add-within-100', 'Add within 100', 2, ['add-within-20']),
  skill('measure-length', 'Measure length', 2, [], false),
]
const problem = (id, question, extra = {}) => ({
  id,
  skill_id: 'add-within-20',
  kind: 'add',
  question,
  operands: [7, 5],
  choices: [],
  story: false,
  ...extra,
})
const button = (w, text) => w.findAll('button').find((b) => b.text().includes(text))

async function teach(name) {
  const w = mount(TeachView)
  await flushPromises()
  await button(w, name).trigger('click')
  await flushPromises()
  return w
}

beforeEach(() => {
  vi.resetAllMocks()
  api.skills.mockResolvedValue(SKILLS)
  api.newProblem.mockResolvedValue(problem('p1', '7 + 5 = ?'))
  api.mistakes.mockResolvedValue([{ id: 'joined-digits', teacher_note: 'Writes 75 for 7 + 5.' }])
  api.hints.mockResolvedValue([
    { step: 'nudge', text: 'Make 10 first.', visual: null, example: null },
  ])
})

describe('TeachView', () => {
  it('lists skills with problems by grade', async () => {
    const w = mount(TeachView)
    await flushPromises()
    expect(w.findAll('h2').map((h) => h.text())).toEqual(['Grade 1', 'Grade 2'])
    expect(w.text()).toContain('Add within 100')
    expect(w.text()).not.toContain('Measure length')
  })

  it('shows a class problem with no learner, and the mistakes to watch for', async () => {
    const w = await teach('Add within 20')
    expect(api.newProblem).toHaveBeenCalledWith('add-within-20')
    expect(w.find('h1').text()).toBe('Add within 20')
    expect(w.find('.question').text()).toBe('7 + 5 = ?')
    expect(w.find('.answer').text()).toBe('?')
    expect(w.find('details.watch').text()).toContain('Writes 75 for 7 + 5.')
  })

  it('shows the answer only when the teacher asks', async () => {
    api.solution.mockResolvedValue({ answer: '12' })
    const w = await teach('Add within 20')
    await button(w, 'Show the answer').trigger('click')
    await flushPromises()
    expect(api.solution).toHaveBeenCalledWith('p1')
    expect(w.find('.answer').text()).toBe('Answer: 12')
    expect(button(w, 'Show the answer')).toBeUndefined()
  })

  it('shows how, then a fresh problem hides the answer and the help', async () => {
    api.solution.mockResolvedValue({ answer: '12' })
    const w = await teach('Add within 20')
    await button(w, 'Show how').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('Make 10 first.')
    await button(w, 'Show the answer').trigger('click')
    await flushPromises()
    api.newProblem.mockResolvedValue(problem('p2', '8 + 6 = ?'))
    await button(w, 'Next problem').trigger('click')
    await flushPromises()
    expect(w.find('.question').text()).toBe('8 + 6 = ?')
    expect(w.find('.answer').text()).toBe('?')
    expect(w.text()).not.toContain('Make 10 first.')
  })

  it('goes back a step to the skill before', async () => {
    const w = await teach('Add within 20')
    await button(w, 'Go back a step').trigger('click')
    await flushPromises()
    expect(api.newProblem).toHaveBeenLastCalledWith('add-within-10')
    expect(w.find('h1').text()).toBe('Add within 10')
    expect(button(w, 'Go back a step')).toBeUndefined() // nothing before it
  })

  it('lists the choices of a word-answer problem', async () => {
    api.newProblem.mockResolvedValue(
      problem('p3', 'Which day comes after Monday?', {
        kind: 'day-after',
        choices: ['Sunday', 'Tuesday'],
      }),
    )
    const w = await teach('Add within 10')
    expect(w.findAll('.choices li').map((li) => li.text())).toEqual(['Sunday', 'Tuesday'])
  })

  it('asks how many got it once the answer shows, and suggests a next step', async () => {
    api.solution.mockResolvedValue({ answer: '12' })
    const w = await teach('Add within 20')
    expect(w.find('.check').exists()).toBe(false)
    await button(w, 'Show the answer').trigger('click')
    await flushPromises()

    await button(w, 'Few').trigger('click')
    expect(w.find('.advice').text()).toContain('Go back a step')
    expect(button(w, 'Few').attributes('aria-pressed')).toBe('true')

    await button(w, 'Some').trigger('click')
    expect(w.find('.advice').text()).toContain('Show how')

    await button(w, 'Most').trigger('click')
    await button(w, 'Move on').trigger('click')
    await flushPromises()
    expect(api.newProblem).toHaveBeenLastCalledWith('add-within-100')
    expect(w.find('h1').text()).toBe('Add within 100')
    expect(w.find('.check').exists()).toBe(false) // a new problem starts unanswered
    expect(api.solution).toHaveBeenCalledTimes(1) // nothing sent about the class
  })

  it('opens a worksheet for the skill and comes back', async () => {
    api.worksheet.mockResolvedValue([])
    const w = await teach('Add within 20')
    await button(w, 'Worksheet').trigger('click')
    await flushPromises()
    expect(api.worksheet).toHaveBeenCalledWith('add-within-20')
    expect(w.find('.question').exists()).toBe(false)
    await button(w, 'Back to teaching').trigger('click')
    expect(w.find('.question').text()).toBe('7 + 5 = ?')
  })

  it('opens straight on a skill from a class group', async () => {
    const w = mount(TeachView, { props: { start: { skillId: 'add-within-20' } } })
    await flushPromises()
    expect(w.find('h1').text()).toBe('Add within 20')
    expect(w.find('.question').text()).toBe('7 + 5 = ?')
  })

  it('opens straight on a worksheet from a class group', async () => {
    api.worksheet.mockResolvedValue([])
    const w = mount(TeachView, { props: { start: { skillId: 'add-within-20', worksheet: true } } })
    await flushPromises()
    expect(api.worksheet).toHaveBeenCalledWith('add-within-20')
    expect(w.find('.question').exists()).toBe(false)
  })

  it('shows the skill list when the group skill has no problems yet', async () => {
    const w = mount(TeachView, { props: { start: { skillId: 'measure-length' } } })
    await flushPromises()
    expect(w.find('h1').text()).toBe('Teach the class')
    expect(api.newProblem).not.toHaveBeenCalled()
  })
})
