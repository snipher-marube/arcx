import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import ClassView from './ClassView.vue'
import { saveCsv } from '../lib/classCsv.js'

vi.mock('../lib/classCsv.js', async (importOriginal) => ({
  ...(await importOriginal()),
  saveCsv: vi.fn(),
}))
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
  mistakes: [],
  checked: {},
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
  mistake_groups: [],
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
  it('shows one class when opened for it, and every learner otherwise', async () => {
    await view()
    expect(api.overview).toHaveBeenLastCalledWith(null)
    const w = mount(ClassView, { props: { schoolClass: { id: 2, name: 'Grade 2' } } })
    await flushPromises()
    expect(api.overview).toHaveBeenLastCalledWith(2)
    expect(w.find('h1').text()).toBe('Class progress: Grade 2')
  })

  it('shows the suggested groups, in order, with their learners', async () => {
    const w = await view()
    const groups = w.findAll('.group')
    expect(groups.map((g) => g.find('h3').text())).toEqual([
      'Count objects to 20 Grade 1',
      'Add within 10 Grade 1',
    ])
    expect(groups[1].findAll('.names li').map((li) => li.text())).toEqual(['🦁 Amani', '🦁 Baraka'])
  })

  it('opens Teach the class or a worksheet for a group', async () => {
    const w = await view()
    const group = w.findAll('.group')[1]
    const button = (text) => group.findAll('button').find((b) => b.text().includes(text))
    await button('Teach this group').trigger('click')
    await button('Worksheet').trigger('click')
    expect(w.emitted('teach')).toEqual([
      [{ skillId: 'add-within-10' }],
      [{ skillId: 'add-within-10', worksheet: true }],
    ])
  })

  it('groups learners by a mistake they keep making, to teach or print for', async () => {
    api.overview.mockResolvedValue({
      ...OVERVIEW,
      mistake_groups: [
        {
          id: 'joined-digits',
          note: 'Writes the two numbers next to each other.',
          skill_id: 'add-within-10',
          learner_ids: [1, 3],
        },
      ],
    })
    const w = await view()
    const group = w.findAll('.group').find((g) => g.text().includes('next to each other'))
    expect(group.findAll('.names li').map((li) => li.text())).toEqual(['🦁 Amani', '🦁 Chebet'])
    const button = (text) => group.findAll('button').find((b) => b.text().includes(text))
    expect(button('Teach with').text()).toContain('Add within 10')
    await button('Teach with').trigger('click')
    await button('Worksheet').trigger('click')
    expect(w.emitted('teach')).toEqual([
      [{ skillId: 'add-within-10' }],
      [{ skillId: 'add-within-10', worksheet: true }],
    ])
  })

  it('shows no mistake groups when no mistake is shared', async () => {
    expect((await view()).text()).not.toContain('Same mistake')
  })

  it('downloads the class progress as a CSV file', async () => {
    const w = await view()
    await w
      .findAll('button')
      .find((b) => b.text().includes('Download'))
      .trigger('click')
    const [text, filename] = saveCsv.mock.calls[0]
    expect(text).toContain('"Amani","Add within 10"')
    expect(filename).toMatch(/^arcx-class-progress-\d{4}-\d{2}-\d{2}\.csv$/)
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

  it('shows the mistakes a learner keeps making, and nothing for the others', async () => {
    const mistakes = [
      { id: 'joined-digits', note: 'Writes the two numbers next to each other.', problems: 3 },
      { id: 'counted-start', note: 'One less than the answer.', problems: 2 },
    ]
    api.overview.mockResolvedValue({
      ...OVERVIEW,
      learners: [{ ...OVERVIEW.learners[0], mistakes }, ...OVERVIEW.learners.slice(1)],
    })
    const w = await view()
    const [amani, baraka] = w.findAll('.learner')
    expect(amani.find('.mistakes h4').text()).toBe('Keeps making these mistakes')
    expect(amani.findAll('.mistakes li').map((li) => li.text().replace(/\s+/g, ' '))).toEqual([
      'Writes the two numbers next to each other. (3 problems recently)',
      'One less than the answer. (2 problems recently)',
    ])
    expect(baraka.find('.mistakes').exists()).toBe(false)
  })

  it('says when there are no learners yet', async () => {
    api.overview.mockResolvedValue({ skills: SKILLS, learners: [], groups: [] })
    const w = await view()
    expect(w.text()).toContain('No learners yet')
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

describe('ClassView skills confirmed by a check', () => {
  it('says which mastered skills a check confirmed, in the summary and the skill list', async () => {
    const amani = {
      ...OVERVIEW.learners[0],
      statuses: { ...OVERVIEW.learners[0].statuses, 'add-within-10': 'mastered' },
      mastered: 2,
      checked: { 'count-to-20': 'placement', 'add-within-10': 'quick-check' },
    }
    const groups = [{ skill_id: 'subtract-within-10', name: 'Subtract within 10', grade: 1, learner_ids: [1] }]
    api.overview.mockResolvedValue({ ...OVERVIEW, learners: [amani], groups })
    const w = await view()
    expect(w.find('.summary').text()).toContain(
      'Mastered 2 of 3 skills (1 by the placement check, 1 by the quick check).',
    )
    const items = w.findAll('.skills li').map((li) => li.text().replace(/\s+/g, ' '))
    expect(items[0]).toBe('Count objects to 20: mastered (by the placement check)')
    expect(items[1]).toBe('Add within 10: mastered (by the quick check)')
    expect(items[2]).toBe('Subtract within 10: not started')
    expect(w.findAll('.dots .mark.checked')).toHaveLength(2)
  })

  it('adds nothing for skills mastered by practice', async () => {
    const w = await view()
    expect(w.find('.summary').text()).toMatch(/^Mastered 1 of 3 skills\./)
    expect(w.findAll('.mark.checked')).toHaveLength(1) // only the legend
  })
})
