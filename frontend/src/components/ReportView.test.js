import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import ReportView from './ReportView.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { classes: vi.fn(), updateClass: vi.fn(), termReport: vi.fn(), startClassAssessment: vi.fn() },
}))

const REPORT = {
  class_name: 'Grade 2 East',
  grade: 2,
  term: '2027-T1',
  since: '2027-01-08T06:12:00+00:00',
  skills: 41,
  learners: [
    { nickname: 'Amani', avatar: 'lion', minutes: 312, mastered: 9, pre: { correct: 11, total: 25 }, post: { correct: 19, total: 25 } },
    { nickname: 'Baraka', avatar: null, minutes: 40, mastered: 2, pre: { correct: 8, total: 25 }, post: null },
  ],
  mistakes: [{ id: 'joined-digits', note: 'Writes the two numbers side by side.', learners: 2 }],
  subtasks: [{ subtask: 'addition', learners: 1, pre_percent: 40, post_percent: 80 }],
}

async function mountReport(props = {}) {
  const w = mount(ReportView, { props })
  await flushPromises()
  return w
}
const button = (w, text) => w.findAll('button').find((b) => b.text().includes(text))

describe('ReportView', () => {
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })
  beforeEach(() => {
    vi.clearAllMocks()
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2027-02-15T10:00:00Z'))
    api.classes.mockResolvedValue([{ id: 1, name: 'My class' }])
    api.termReport.mockResolvedValue(REPORT)
  })

  it('loads this term for the only class, and another term when chosen', async () => {
    const w = await mountReport()
    expect(api.termReport).toHaveBeenCalledWith(1, '2027-T1')
    await w.find('select').setValue('2026-T3')
    await flushPromises()
    expect(api.termReport).toHaveBeenLastCalledWith(1, '2026-T3')
  })

  it('starts the pre or post assessment for the chosen class and term', async () => {
    api.startClassAssessment.mockResolvedValue({ started: 28, skipped: 2 })
    const w = await mountReport({ schoolClass: { id: 4, name: 'Grade 2 East' } })
    await button(w, 'Start the post assessment').trigger('click')
    await flushPromises()
    expect(api.startClassAssessment).toHaveBeenCalledWith(4, 'post', '2027-T1')
    expect(w.find('[role="status"]').text()).toBe('Started for 28 learners. 2 already had it.')
  })

  it('asks for the grade of a class without one, and saves it before starting', async () => {
    api.classes.mockResolvedValue([{ id: 1, name: 'My class', grade: null, year: 2027 }])
    api.termReport.mockResolvedValue({ ...REPORT, grade: null })
    api.startClassAssessment.mockResolvedValue({ started: 2, skipped: 0 })
    const w = await mountReport()
    await w.findAll('select')[1].setValue('2')
    await button(w, 'Start the pre assessment').trigger('click')
    await flushPromises()
    expect(api.updateClass).toHaveBeenCalledWith(1, { name: 'My class', year: 2027, grade: 2 })
    expect(api.startClassAssessment).toHaveBeenCalledWith(1, 'pre', '2027-T1')
    expect(w.findAll('select')).toHaveLength(1) // the class has a grade now
  })

  it('never asks for the grade of a class that has one', async () => {
    const w = await mountReport()
    expect(w.findAll('select')).toHaveLength(1)
    api.startClassAssessment.mockResolvedValue({ started: 2, skipped: 0 })
    await button(w, 'Start the pre assessment').trigger('click')
    await flushPromises()
    expect(api.updateClass).not.toHaveBeenCalled()
  })

  it('prints with the browser', async () => {
    const print = vi.fn()
    vi.stubGlobal('print', print)
    const w = await mountReport()
    await button(w, 'Print').trigger('click')
    expect(print).toHaveBeenCalled()
  })

  it('shows nicknames, minutes, mastery, scores, change and mistakes (print layout)', async () => {
    const w = await mountReport()
    const rows = w.findAll('tbody tr').map((r) => r.findAll('th, td').map((c) => c.text()))
    expect(rows).toEqual([
      ['Amani', '312', '9 of 41', '11 / 25', '19 / 25'],
      ['Baraka', '40', '2 of 41', '8 / 25', '–'],
      ['Addition', '1', '40%', '80%', '+40'],
    ])
    expect(w.find('.mistakes li').text()).toBe('2 learners: Writes the two numbers side by side.')
    expect(w.find('.sheet').html()).toMatchSnapshot()
  })

  it('explains empty sections', async () => {
    api.termReport.mockResolvedValue({ ...REPORT, learners: [], mistakes: [], subtasks: [], since: null })
    const w = await mountReport()
    expect(w.text()).toContain('This class has no learners yet.')
    expect(w.text()).toContain('All practice so far.')
    expect(w.text()).toContain('Shown when learners have finished both')
  })
})
