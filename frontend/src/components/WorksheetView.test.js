import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import WorksheetView from './WorksheetView.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { worksheet: vi.fn() },
}))

const SKILL = { id: 'add-within-20', name: 'Add within 20' }
const SUM = {
  kind: 'add',
  question: '7 + 5 = ?',
  operands: [7, 5],
  choices: [],
  answer: '12',
  mistakes: [
    { answers: ['75'], teacher_note: 'Writes the two numbers next to each other.' },
    { answers: ['11', '13'], teacher_note: 'Off by one.' },
  ],
}
const DAY = {
  kind: 'day-after',
  question: 'Which day comes after Monday?',
  operands: [0],
  choices: ['Sunday', 'Tuesday'],
  answer: 'Tuesday',
  mistakes: [],
}
const button = (w, text) => w.findAll('button').find((b) => b.text().includes(text))

async function sheet() {
  const w = mount(WorksheetView, { props: { skill: SKILL } })
  await flushPromises()
  return w
}

beforeEach(() => {
  vi.resetAllMocks()
  api.worksheet.mockResolvedValue([SUM, DAY])
})

describe('WorksheetView', () => {
  it('shows the problems with a space to answer or words to circle', async () => {
    const w = await sheet()
    expect(api.worksheet).toHaveBeenCalledWith('add-within-20')
    const items = w.findAll('.problems > li')
    expect(items.map((li) => li.find('.question').text())).toEqual([
      '7 + 5 = ?',
      'Which day comes after Monday?',
    ])
    expect(items[0].find('.blank').exists()).toBe(true)
    expect(items[1].find('.choices').text()).toContain('Tuesday')
    expect(w.find('.problems').text()).not.toContain('12') // answers only in the key
  })

  it('has an answer key naming the mistake behind wrong answers', async () => {
    const key = (await sheet()).find('.key')
    const [sum, day] = key.findAll('.answers > li')
    expect(sum.find('strong').text()).toBe('12')
    expect(sum.findAll('.wrong').map((w) => w.text())).toEqual(['75 → A', '11 or 13 → B'])
    expect(day.text()).toBe('Tuesday')
    expect(key.findAll('.notes dt').map((d) => d.text())).toEqual(['A', 'B'])
    expect(key.find('.notes').text()).toContain('Writes the two numbers next to each other.')
  })

  it('prints, and fetches new problems', async () => {
    const print = vi.fn()
    vi.stubGlobal('print', print) // happy-dom has no window.print
    const w = await sheet()
    await button(w, 'Print').trigger('click')
    expect(print).toHaveBeenCalled()
    await button(w, 'New problems').trigger('click')
    await flushPromises()
    expect(api.worksheet).toHaveBeenCalledTimes(2)
  })

  it('says when the worksheet could not load', async () => {
    api.worksheet.mockRejectedValue(new Error('No connection'))
    const w = await sheet()
    expect(w.find('[role="alert"]').text()).toContain('No connection')
    expect(button(w, 'Print').attributes('disabled')).toBeDefined()
  })
})
