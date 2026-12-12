import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '../lib/api.js'
import LearnerPicker from './LearnerPicker.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { listLearners: vi.fn(), createLearner: vi.fn(), classes: vi.fn() },
}))

const AMANI = { id: 1, nickname: 'Amani', avatar: 'zebra', created_at: '' }

async function picker(learners = [AMANI]) {
  api.listLearners.mockResolvedValue(learners)
  const w = mount(LearnerPicker)
  await flushPromises()
  return w
}

beforeEach(() => vi.resetAllMocks())
afterEach(() => vi.restoreAllMocks())

// happy-dom checks `pattern` without Unicode support, so the nickname pattern
// ([\p{L}]...) never matches there. Real browsers do support it, so for the form
// tests the browser's own check is treated as passing. The backend checks too.
function browserAcceptsNickname() {
  vi.spyOn(HTMLFormElement.prototype, 'checkValidity').mockReturnValue(true)
}

describe('LearnerPicker', () => {
  it('lists learners and picks one', async () => {
    const w = await picker()
    await w.find('button.learner').trigger('click')
    expect(w.emitted('chosen')[0]).toEqual([AMANI])
  })

  it('opens the new learner form straight away on a new device', async () => {
    const w = await picker([])
    expect(w.find('form.new').exists()).toBe(true)
  })

  it('shows children nothing for grown-ups: only a way to their sign-in page', async () => {
    const w = await picker()
    expect(w.text()).not.toContain('Teach the class')
    expect(w.text()).not.toContain('Check level')
    expect(w.find('#grown-ups-pin').exists()).toBe(false)
    await w.find('button.grown-ups').trigger('click')
    expect(w.emitted('grown-ups')).toHaveLength(1)
  })

  it('creates a learner card with a nickname and an animal', async () => {
    const created = { id: 2, nickname: 'Baraka', avatar: 'lion', created_at: '' }
    api.createLearner.mockResolvedValue(created)
    browserAcceptsNickname()
    const w = await picker([])
    await w.find('#nickname').setValue('  Baraka ')
    await w.find('form.new').trigger('submit')
    await flushPromises()
    expect(api.createLearner).toHaveBeenCalledWith('Baraka', 'lion', null)
    expect(w.emitted('chosen')[0]).toEqual([created])
  })

  it('asks for letters only when the browser rejects the nickname', async () => {
    vi.spyOn(HTMLFormElement.prototype, 'checkValidity').mockReturnValue(false)
    const w = await picker([])
    await w.find('#nickname').setValue('0712345678')
    await w.find('form.new').trigger('submit')
    expect(w.find('#nickname-error').text()).toContain('Use letters only')
    expect(api.createLearner).not.toHaveBeenCalled()
  })

  it('says kindly when a nickname is taken', async () => {
    api.createLearner.mockRejectedValue(new ApiError(409, 'taken'))
    browserAcceptsNickname()
    const w = await picker([])
    await w.find('#nickname').setValue('Amani')
    await w.find('form.new').trigger('submit')
    await flushPromises()
    expect(w.find('#nickname-error').text()).toContain('That nickname is already used')
    expect(w.find('#nickname').attributes('aria-invalid')).toBe('true')
  })

  describe('with more than one class', () => {
    const CLASSES = [
      { id: 1, code: 'g1', name: 'Grade 1', grade: 1, year: 2027 },
      { id: 2, code: 'g2', name: 'Grade 2', grade: 2, year: 2027 },
    ]
    const BARAKA = { id: 2, nickname: 'Baraka', avatar: 'lion', created_at: '', class_id: 2 }

    afterEach(() => localStorage.clear())

    async function twoClasses() {
      api.classes.mockResolvedValue(CLASSES)
      return picker([{ ...AMANI, class_id: 1 }, BARAKA])
    }
    const names = (w) => w.findAll('.learners .learner').map((b) => b.text().trim())

    it('shows one class at a time, and remembers the choice on this device', async () => {
      const w = await twoClasses()
      expect(names(w)).toEqual(['🦓 Amani'])
      await w.findAll('.classes button')[1].trigger('click')
      expect(names(w)).toEqual(['🦁 Baraka'])
      expect(localStorage.getItem('arcx-class')).toBe('2')
      expect(names(await twoClasses())).toEqual(['🦁 Baraka'])
    })

    it('adds a new learner to the chosen class', async () => {
      browserAcceptsNickname()
      localStorage.setItem('arcx-class', '2')
      api.createLearner.mockResolvedValue(BARAKA)
      const w = await twoClasses()
      await w.find('.primary').trigger('click') // "I'm new here"
      await w.find('#nickname').setValue('Zawadi')
      await w.find('form.new').trigger('submit')
      await flushPromises()
      expect(api.createLearner).toHaveBeenCalledWith('Zawadi', 'lion', 2)
    })

    it('shows no class choice with one class', async () => {
      api.classes.mockResolvedValue(CLASSES.slice(0, 1))
      const w = await picker([{ ...AMANI, class_id: 1 }])
      expect(w.find('.classes').exists()).toBe(false)
      expect(names(w)).toEqual(['🦓 Amani'])
    })
  })
})

describe('LearnerPicker finding a card', () => {
  const CLASS = ['Amina', 'Baraka', 'Kamau', 'Neema', 'Otieno', 'Wanjiru', 'Zawadi', 'Ábaro'].map(
    (nickname, i) => ({ id: i + 1, nickname, avatar: 'lion', created_at: '' }),
  )
  const names = (w) => w.findAll('.learners .learner').map((b) => b.text().replace(/^\S+\s+/, ''))
  const letter = (w, l) => w.findAll('.letters button').find((b) => b.text() === l)

  it('has no search for a handful of learners, who all fit at a glance', async () => {
    const w = await picker(CLASS.slice(0, 6))
    expect(w.find('.find').exists()).toBe(false)
  })

  it('offers a button per first letter, and the letter shows only those names', async () => {
    const w = await picker(CLASS)
    // "Ábaro" files under A, with Amina.
    expect(w.findAll('.letters button').map((b) => b.text())).toEqual(['All', 'A', 'B', 'K', 'N', 'O', 'W', 'Z'])
    await letter(w, 'A').trigger('click')
    expect(names(w)).toEqual(['Amina', 'Ábaro'])
    expect(letter(w, 'A').attributes('aria-pressed')).toBe('true')
    await letter(w, 'A').trigger('click') // again: everyone
    expect(names(w)).toHaveLength(8)
  })

  it('finds names by typing, ignoring capitals and accents', async () => {
    const w = await picker(CLASS)
    await w.find('.search input').setValue('ANI')
    expect(names(w)).toEqual([])
    await w.find('.search input').setValue('wan')
    expect(names(w)).toEqual(['Wanjiru'])
    await w.find('.search input').setValue('aba')
    expect(names(w)).toEqual(['Ábaro']) // the accent doesn't matter
  })

  it('opens the only name left on Enter', async () => {
    const w = await picker(CLASS)
    const input = w.find('.search input')
    await input.setValue('a')
    await input.trigger('keydown', { key: 'Enter' })
    expect(w.emitted('chosen')).toBeUndefined() // several names: Enter does nothing
    await input.setValue('zaw')
    await input.trigger('keydown', { key: 'Enter' })
    expect(w.emitted('chosen')).toEqual([[CLASS[6]]])
  })

  it('says kindly when no name matches, and All brings everyone back', async () => {
    const w = await picker(CLASS)
    await w.find('.search input').setValue('xyz')
    expect(w.find('.no-match').text()).toContain('Tap All')
    await letter(w, 'All').trigger('click')
    expect(names(w)).toHaveLength(8)
    expect(w.find('.search input').element.value).toBe('')
  })
})
