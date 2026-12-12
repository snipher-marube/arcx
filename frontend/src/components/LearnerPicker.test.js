import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import { homePractice } from '../lib/homePractice.js'
import LearnerPicker from './LearnerPicker.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { listLearners: vi.fn(), classes: vi.fn() },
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

describe('LearnerPicker', () => {
  it('asks for the secret pictures before the card opens', async () => {
    const w = await picker()
    await w.find('button.learner').trigger('click')
    const pad = w.findComponent({ name: 'LearnerPictures' })
    expect(pad.props('learner')).toEqual(AMANI)
    expect(w.emitted('chosen')).toBeUndefined()
    await pad.vm.$emit('back')
    expect(w.find('button.learner').exists()).toBe(true)
    await w.find('button.learner').trigger('click')
    await w.findComponent({ name: 'LearnerPictures' }).vm.$emit('signed-in')
    expect(w.emitted('chosen')[0]).toEqual([AMANI])
  })

  it('opens practice taken home when the hub is out of reach', async () => {
    homePractice.save({ public_id: 'p-1', nickname: 'Amani', avatar: 'zebra' }, { name: 'x', problems: [] })
    try {
      api.classes.mockRejectedValue(Object.assign(new Error("Can't reach the tutor."), { status: 0 }))
      const w = mount(LearnerPicker)
      await flushPromises()
      expect(w.find('[role="alert"]').exists()).toBe(true)
      await w.findAll('button').find((b) => b.text().includes('Practise at home: Amani')).trigger('click')
      expect(w.emitted('home')).toHaveLength(1)
    } finally {
      homePractice.clear()
    }
  })

  it('hides practice taken home while the hub is in reach (a shared tablet)', async () => {
    homePractice.save({ public_id: 'p-1', nickname: 'Amani', avatar: 'zebra' }, { name: 'x', problems: [] })
    try {
      api.classes.mockResolvedValue([])
      api.listLearners.mockResolvedValue([])
      const w = mount(LearnerPicker)
      await flushPromises()
      expect(w.text()).not.toContain('Practise at home')
    } finally {
      homePractice.clear()
    }
  })

  it('asks children to see their teacher when there are no cards yet', async () => {
    const w = await picker([])
    expect(w.text()).toContain('Ask your teacher to make your card')
    expect(w.find('form').exists()).toBe(false)
  })

  it('shows children nothing for grown-ups: only a way to their sign-in page', async () => {
    const w = await picker()
    expect(w.text()).not.toContain('Teach the class')
    expect(w.text()).not.toContain('Check level')
    expect(w.find('#grown-ups-pin').exists()).toBe(false)
    await w.find('button.grown-ups').trigger('click')
    expect(w.emitted('grown-ups')).toHaveLength(1)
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

    it("shows only this device's class, asking the hub for no other, with no way to switch", async () => {
      localStorage.setItem('arcx-class', '2')
      api.classes.mockResolvedValue(CLASSES)
      api.listLearners.mockResolvedValue([BARAKA])
      const w = mount(LearnerPicker)
      await flushPromises()
      expect(api.listLearners).toHaveBeenCalledWith(2)
      expect(w.find('.class-name').text()).toBe('Grade 2')
      expect(names(w)).toEqual(['🦁 Baraka'])
      expect(w.find('.classes').exists()).toBe(false)
    })

    it('shows the first class until a teacher sets one', async () => {
      await twoClasses()
      expect(api.listLearners).toHaveBeenCalledWith(1)
    })

    it('names no class, and asks for all cards, with one class', async () => {
      api.classes.mockResolvedValue(CLASSES.slice(0, 1))
      const w = await picker([{ ...AMANI, class_id: 1 }])
      expect(w.find('.class-name').exists()).toBe(false)
      expect(api.listLearners).toHaveBeenCalledWith(undefined)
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
