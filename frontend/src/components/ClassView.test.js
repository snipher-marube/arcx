import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import ClassView from './ClassView.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { overview: vi.fn() },
}))

const SKILLS = [
  { id: 'count-to-20', name: 'Count objects to 20', grade: 1 },
  { id: 'add-within-10', name: 'Add within 10', grade: 1 },
  { id: 'subtract-within-10', name: 'Subtract within 10', grade: 1 },
]
const learner = (id, nickname, working_on, statuses, extra = {}) => ({
  id,
  nickname,
  avatar: 'lion',
  working_on,
  mastered: Object.values(statuses).filter((s) => s === 'mastered').length,
  statuses,
  last_practised: null,
  ...extra,
})
const OVERVIEW = {
  skills: SKILLS,
  learners: [
    learner(1, 'Amani', 'add-within-10', {
      'count-to-20': 'mastered',
      'add-within-10': 'practising',
      'subtract-within-10': 'not-started',
    }),
    learner(2, 'Baraka', 'add-within-10', {
      'count-to-20': 'mastered',
      'add-within-10': 'not-started',
      'subtract-within-10': 'not-started',
    }),
    learner(3, 'Chebet', 'count-to-20', {
      'count-to-20': 'practising',
      'add-within-10': 'not-started',
      'subtract-within-10': 'not-started',
    }),
  ],
  groups: [
    { skill_id: 'count-to-20', name: 'Count objects to 20', grade: 1, learner_ids: [3] },
    { skill_id: 'add-within-10', name: 'Add within 10', grade: 1, learner_ids: [1, 2] },
  ],
}

async function view() {
  const w = mount(ClassView)
  await flushPromises()
  return w
}

beforeEach(() => {
  vi.resetAllMocks()
  api.overview.mockResolvedValue(OVERVIEW)
})

describe('ClassView', () => {
  it('shows the suggested groups, in order, with their learners', async () => {
    const w = await view()
    const groups = w.findAll('.group')
    expect(groups.map((g) => g.find('h3').text())).toEqual([
      'Count objects to 20 Grade 1',
      'Add within 10 Grade 1',
    ])
    expect(groups[1].findAll('.names li').map((li) => li.text())).toEqual(['🦁 Amani', '🦁 Baraka'])
  })

  it('shows each learner with what they are working on', async () => {
    const w = await view()
    const amani = w.findAll('.learner')[0]
    expect(amani.find('h3').text()).toContain('Amani')
    expect(amani.find('.summary').text().replace(/\s+/g, ' ')).toBe(
      'Mastered 1 of 3 skills. Working on Add within 10. Not practised yet.',
    )
  })

  it('shows a mark per skill, and names each skill with its status', async () => {
    const w = await view()
    const amani = w.findAll('.learner')[0]
    const marks = amani.findAll('.dots .mark')
    expect(marks.map((m) => m.classes()[1])).toEqual(['mastered', 'practising', 'not-started'])
    expect(amani.findAll('.skills li').map((li) => li.text().replace(/\s+/g, ' '))).toEqual([
      'Count objects to 20: mastered',
      'Add within 10: practising',
      'Subtract within 10: not started',
    ])
  })

  it('says when there are no learners yet', async () => {
    api.overview.mockResolvedValue({ skills: SKILLS, learners: [], groups: [] })
    const w = await view()
    expect(w.text()).toContain('No learners yet.')
    expect(w.find('.group').exists()).toBe(false)
  })

  it('shows an error with a way to try again', async () => {
    api.overview.mockRejectedValueOnce(new Error("Can't reach the tutor."))
    const w = await view()
    expect(w.find('[role="alert"]').text()).toContain("Can't reach the tutor.")
    await w.findAll('button').find((b) => b.text() === 'Try again').trigger('click')
    await flushPromises()
    expect(w.findAll('.learner')).toHaveLength(3)
  })

  it('goes back', async () => {
    const w = await view()
    await w.findAll('button').find((b) => b.text().includes('Back')).trigger('click')
    expect(w.emitted('back')).toHaveLength(1)
  })
})
