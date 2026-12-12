import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api, grownUps } from '../lib/api.js'
import { speechAvailable } from '../lib/speech.js'
import LearnerPicker from './LearnerPicker.vue'

// A plain ref, so a test can say whether this device has a voice.
vi.mock('../lib/speech.js', async (importOriginal) => {
  const { ref } = await import('vue')
  return { ...(await importOriginal()), speechAvailable: ref(false) }
})

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { listLearners: vi.fn(), createLearner: vi.fn(), updateStatus: vi.fn(), hubStatus: vi.fn(), classes: vi.fn(), aiStatus: vi.fn() },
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

const NEWER = (file) => ({
  current: '0.1.1',
  available: {
    version: '0.2.0',
    page_url: 'https://github.com/o/r/releases/tag/v0.2.0',
    download_url: `https://github.com/o/r/releases/download/v0.2.0/${file}`,
  },
})

describe('LearnerPicker', () => {
  it('tells grown-ups why Read aloud is off when there is no voice', async () => {
    // The test browser has no speech voices, like many Linux browsers.
    const w = await picker()
    const note = w.find('details.grown-ups .no-voice')
    expect(note.text()).toContain('no English voice')
    expect(note.find('code').text()).toBe('sudo apt install speech-dispatcher-espeak-ng')
  })

  it('says nothing about voices when Read aloud works', async () => {
    speechAvailable.value = true
    try {
      const w = await picker()
      expect(w.find('.no-voice').exists()).toBe(false)
    } finally {
      speechAvailable.value = false
    }
  })

  it('shows no update notice when the tutor is up to date', async () => {
    api.updateStatus.mockResolvedValue({ current: '0.1.1', available: null })
    const w = await picker()
    expect(w.find('.update').exists()).toBe(false)
    expect(w.find('summary').text()).toBe('For teachers and parents')
  })

  it('shows no update notice when the check fails', async () => {
    api.updateStatus.mockRejectedValue(new ApiError(0, 'offline'))
    const w = await picker()
    expect(w.find('.update').exists()).toBe(false)
    expect(w.find('[role="alert"]').exists()).toBe(false)
  })

  it('tells teachers and parents about a new version on Windows', async () => {
    api.updateStatus.mockResolvedValue(NEWER('ARCxSetup-0.2.0.exe'))
    const w = await picker()
    const section = w.find('details.grown-ups')
    expect(section.find('summary').text()).toContain('update available')
    const notice = section.find('.update')
    expect(notice.text()).toContain('ARCx 0.2.0 is available')
    expect(notice.text()).toContain('This computer has 0.1.1')
    const links = notice.findAll('a')
    expect(links[0].attributes('href')).toMatch(/ARCxSetup-0\.2\.0\.exe$/)
    expect(notice.find('code').exists()).toBe(false)
  })

  it('gives the apt command for a new version on Linux', async () => {
    api.updateStatus.mockResolvedValue(NEWER('arcx_0.2.0_amd64.deb'))
    const w = await picker()
    expect(w.find('.update code').text()).toBe('sudo apt install ./arcx_0.2.0_amd64.deb')
  })

  it('lists learners and picks one', async () => {
    const w = await picker()
    await w.find('button.learner').trigger('click')
    expect(w.emitted('chosen')[0]).toEqual([AMANI])
  })

  it('opens the new learner form straight away on a new device', async () => {
    const w = await picker([])
    expect(w.find('form.new').exists()).toBe(true)
    // Teachers can still teach the class; there's no class progress to see yet.
    const section = w.find('details.grown-ups')
    expect(section.text()).toContain('Teach the class')
    expect(section.text()).not.toContain('See class progress')
  })

  it('keeps "Check level" in a closed section for teachers and parents', async () => {
    const w = await picker()
    const section = w.find('details.grown-ups')
    expect(section.attributes('open')).toBeUndefined()
    expect(section.find('summary').text()).toBe('For teachers and parents')
    const check = section.findAll('button').find((b) => b.text().includes('Check level'))
    expect(check.text()).toContain('Check level for Amani')
    await check.trigger('click')
    expect(w.emitted('check-level')[0]).toEqual([AMANI])
  })

  it('opens class progress from the teachers and parents section', async () => {
    const w = await picker()
    const button = w.find('details.grown-ups').findAll('button').find((b) => b.text() === 'See class progress')
    await button.trigger('click')
    expect(w.emitted('class-progress')).toHaveLength(1)
  })

  it('opens Teach mode from the teachers and parents section', async () => {
    const w = await picker()
    const button = w.find('details.grown-ups').findAll('button').find((b) => b.text().includes('Teach the class'))
    await button.trigger('click')
    expect(w.emitted('teach')).toHaveLength(1)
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

  it('asks for the grown-ups PIN before showing the section when the hub has one', async () => {
    api.hubStatus.mockResolvedValue({ pin_required: true })
    const w = await picker()
    const section = w.find('details.grown-ups')
    expect(section.find('#grown-ups-pin').exists()).toBe(true)
    expect(section.text()).not.toContain('See class progress')
    await section.findComponent({ name: 'PinPad' }).vm.$emit('unlocked')
    expect(section.find('#grown-ups-pin').exists()).toBe(false)
    expect(section.text()).toContain('See class progress')
  })

  it('does not ask again in a tab that already typed the PIN', async () => {
    api.hubStatus.mockResolvedValue({ pin_required: true })
    grownUps.token = 'abc'
    try {
      const w = await picker()
      expect(w.find('#grown-ups-pin').exists()).toBe(false)
    } finally {
      grownUps.token = null
    }
  })

  it('shows the section straight away when the hub has no PIN', async () => {
    api.hubStatus.mockResolvedValue({ pin_required: false })
    const w = await picker()
    expect(w.find('#grown-ups-pin').exists()).toBe(false)
    expect(w.find('details.grown-ups').text()).toContain('See class progress')
  })

  it('shows each PIN only its own part: teaching, or running the hub', async () => {
    api.hubStatus.mockResolvedValue({ pin_required: false })
    const headings = (w) => w.find('details.grown-ups').findAll('h2').map((h) => h.text())
    try {
      grownUps.roles = ['teacher']
      const teacher = await picker()
      expect(headings(teacher)).toEqual(['Teaching', "Check a learner's level"])
      expect(teacher.text()).not.toContain('Content packs')

      grownUps.roles = ['hub']
      const hub = await picker()
      expect(headings(hub)).toEqual(['Running this hub', 'This computer'])
      expect(hub.text()).not.toContain('See class progress')
      const health = hub.findAll('button').find((b) => b.text() === 'Hub health')
      await health.trigger('click')
      expect(hub.emitted('health')).toHaveLength(1)
    } finally {
      grownUps.roles = null
    }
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

    it('opens class progress for the chosen class', async () => {
      const w = await twoClasses()
      const buttons = w.find('details.grown-ups').findAll('button')
      await buttons.find((b) => b.text() === 'See class progress').trigger('click')
      expect(w.emitted('class-progress')[0]).toEqual([CLASSES[0]])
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

describe('LearnerPicker AI helper status', () => {
  async function opened(status) {
    if (status instanceof Error) api.aiStatus.mockRejectedValue(status)
    else api.aiStatus.mockResolvedValue({ status, model: 'qwen2.5:1.5b' })
    const w = await picker()
    const details = w.find('details.grown-ups')
    details.element.open = true
    await details.trigger('toggle')
    await flushPromises()
    return w
  }
  const row = (w) => w.findAll('.status .row')[0]

  it('checks the helper when the section opens, not before', async () => {
    api.aiStatus.mockResolvedValue({ status: 'on', model: 'qwen2.5:1.5b' })
    await picker()
    expect(api.aiStatus).not.toHaveBeenCalled()
  })

  it('says the helper is on, with no fix and no button', async () => {
    const w = await opened('on')
    expect(row(w).find('.state').text()).toBe('On')
    expect(row(w).find('code').exists()).toBe(false)
    expect(row(w).find('button').exists()).toBe(false)
  })

  it('says how to start it when it is off, and checks again', async () => {
    const w = await opened('off')
    expect(row(w).find('.state').text()).toBe('Off')
    expect(row(w).text()).toContain('open Ollama from the Start menu')
    expect(row(w).find('code').text()).toBe('sudo systemctl start ollama')
    api.aiStatus.mockResolvedValue({ status: 'on', model: 'qwen2.5:1.5b' })
    await row(w).find('button').trigger('click')
    await flushPromises()
    expect(row(w).find('.state').text()).toBe('On')
  })

  it('names the model to download when Ollama has not got it', async () => {
    const w = await opened('no-model')
    expect(row(w).find('.state').text()).toBe('Model not downloaded')
    expect(row(w).text()).toContain('downloads qwen2.5:1.5b')
  })

  it('counts the helper as off when the hub cannot be asked', async () => {
    const w = await opened(new Error('offline'))
    expect(row(w).find('.state').text()).toBe('Off')
  })
})
