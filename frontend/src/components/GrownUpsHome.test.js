import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api, grownUps } from '../lib/api.js'
import { speechAvailable } from '../lib/speech.js'
import GrownUpsHome from './GrownUpsHome.vue'

// A plain ref, so a test can say whether this device has a voice.
vi.mock('../lib/speech.js', async (importOriginal) => {
  const { ref } = await import('vue')
  return { ...(await importOriginal()), speechAvailable: ref(false) }
})

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { listLearners: vi.fn(), updateStatus: vi.fn(), classes: vi.fn(), aiStatus: vi.fn(), newPictures: vi.fn(), network: vi.fn(), setNetwork: vi.fn() },
}))

const AMANI = { id: 1, public_id: 'p-1', nickname: 'Amani', avatar: 'zebra', created_at: '', pictures: ['sun', 'fish', 'car'] }
const NEWER = (file) => ({
  current: '0.1.1',
  available: {
    version: '0.2.0',
    page_url: 'https://github.com/o/r/releases/tag/v0.2.0',
    download_url: `https://github.com/o/r/releases/download/v0.2.0/${file}`,
  },
})

// Signed in with `roles` (one PIN: both parts).
async function home({ learners = [AMANI], roles = ['teacher', 'hub'] } = {}) {
  grownUps.token = 'tok'
  grownUps.roles = roles
  api.listLearners.mockResolvedValue(learners)
  api.updateStatus.mockResolvedValue({ current: '0.1.1', available: null })
  api.aiStatus.mockResolvedValue({ status: 'on', model: 'qwen2.5:1.5b' })
  const w = mount(GrownUpsHome)
  await flushPromises()
  return w
}
const button = (w, text) => w.findAll('button').find((b) => b.text().includes(text))

beforeEach(() => vi.resetAllMocks())
afterEach(() => {
  grownUps.signOut()
  localStorage.clear()
})

describe('GrownUpsHome', () => {
  it('shows each PIN only its own part: teaching, or running the hub', async () => {
    const headings = (w) => w.findAll('h2').map((h) => h.text())
    const teacher = await home({ roles: ['teacher'] })
    expect(teacher.find('h1').text()).toBe('Teacher home')
    expect(headings(teacher)).toEqual(['Teaching', 'Learners and their pictures', 'Make a learner card'])
    expect(teacher.text()).not.toContain('Content packs')
    expect(api.aiStatus).not.toHaveBeenCalled()

    const hub = await home({ roles: ['hub'] })
    expect(hub.find('h1').text()).toBe('Hub admin home')
    expect(headings(hub)).toEqual(['Running this hub', 'This computer'])
    expect(hub.text()).not.toContain('See class progress')
    await button(hub, 'Hub health').trigger('click')
    expect(hub.emitted('health')).toHaveLength(1)
  })

  it('opens the teaching screens, for the class this device was last used for', async () => {
    const CLASSES = [
      { id: 1, name: 'Grade 1' },
      { id: 2, name: 'Grade 2' },
    ]
    localStorage.setItem('arcx-class', '2')
    api.classes.mockResolvedValue(CLASSES)
    const w = await home({ learners: [{ ...AMANI, class_id: 2 }] })
    await button(w, 'See class progress').trigger('click')
    expect(w.emitted('class-progress')[0]).toEqual([CLASSES[1]])
    await button(w, 'Teach the class').trigger('click')
    expect(w.emitted('teach')).toHaveLength(1)
  })

  it('re-runs a learner\'s level check', async () => {
    const w = await home()
    const check = button(w, 'Check level')
    expect(check.text()).toContain('Check level for Amani')
    await check.trigger('click')
    expect(w.emitted('check-level')[0]).toEqual([AMANI])
  })

  it('with no learners yet, can still teach the class', async () => {
    const w = await home({ learners: [] })
    expect(w.text()).toContain('Teach the class')
    expect(w.text()).not.toContain('See class progress')
  })

  it('tells whoever runs the hub about a new version', async () => {
    grownUps.token = 'tok'
    grownUps.roles = ['hub']
    api.listLearners.mockResolvedValue([])
    api.aiStatus.mockResolvedValue({ status: 'on', model: '' })
    api.updateStatus.mockResolvedValue(NEWER('arcx_0.2.0_amd64.deb'))
    const w = mount(GrownUpsHome)
    await flushPromises()
    expect(w.find('.update').text()).toContain('ARCx 0.2.0 is available')
    expect(w.find('.update code').text()).toBe('sudo apt install ./arcx_0.2.0_amd64.deb')
  })

  it('shows no update notice when the check fails', async () => {
    grownUps.token = 'tok'
    grownUps.roles = ['hub']
    api.listLearners.mockResolvedValue([])
    api.aiStatus.mockResolvedValue({ status: 'on', model: '' })
    api.updateStatus.mockRejectedValue(new ApiError(0, 'offline'))
    const w = mount(GrownUpsHome)
    await flushPromises()
    expect(w.find('.update').exists()).toBe(false)
  })

  it('tells grown-ups why Read aloud is off when there is no voice', async () => {
    const note = (await home()).find('.no-voice')
    expect(note.text()).toContain('no English voice')
    expect(note.find('code').text()).toBe('sudo apt install speech-dispatcher-espeak-ng')
    speechAvailable.value = true
    try {
      expect((await home()).find('.no-voice').exists()).toBe(false)
    } finally {
      speechAvailable.value = false
    }
  })
})

describe('GrownUpsHome AI helper status', () => {
  const row = (w) => w.findAll('.status .row')[0]

  it('says the helper is on, with no fix and no button', async () => {
    const w = await home()
    expect(row(w).find('.state').text()).toBe('On')
    expect(row(w).find('code').exists()).toBe(false)
    expect(row(w).find('button').exists()).toBe(false)
  })

  it('says how to start it when it is off, and checks again', async () => {
    grownUps.token = 'tok'
    grownUps.roles = ['hub']
    api.listLearners.mockResolvedValue([])
    api.aiStatus.mockResolvedValue({ status: 'off', model: '' })
    const w = mount(GrownUpsHome)
    await flushPromises()
    expect(row(w).find('.state').text()).toBe('Off')
    expect(row(w).text()).toContain('open Ollama from the Start menu')
    expect(row(w).find('code').text()).toBe('sudo systemctl start ollama')
    api.aiStatus.mockResolvedValue({ status: 'on', model: 'qwen2.5:1.5b' })
    await row(w).find('button').trigger('click')
    await flushPromises()
    expect(row(w).find('.state').text()).toBe('On')
  })

  it('names the model to download when Ollama has not got it, and counts no answer as off', async () => {
    for (const [answer, state] of [
      [{ status: 'no-model', model: 'qwen2.5:1.5b' }, 'Model not downloaded'],
      [new Error('offline'), 'Off'],
    ]) {
      grownUps.token = 'tok'
      grownUps.roles = ['hub']
      api.listLearners.mockResolvedValue([])
      if (answer instanceof Error) api.aiStatus.mockRejectedValue(answer)
      else api.aiStatus.mockResolvedValue(answer)
      const w = mount(GrownUpsHome)
      await flushPromises()
      expect(row(w).find('.state').text()).toBe(state)
    }
  })
})

describe('GrownUpsHome learner cards', () => {
  it('shows each learner\'s secret pictures, and gives new ones', async () => {
    const w = await home({ roles: ['teacher'] })
    const secret = w.find('.levels .secret')
    expect(secret.text()).toBe('☀️🐟🚗')
    expect(secret.attributes('aria-label')).toBe("Amani's secret pictures: Sun, Fish, Car")
    api.newPictures.mockResolvedValue({ ...AMANI, pictures: ['star', 'drum', 'cup'] })
    await button(w, 'New pictures').trigger('click')
    await flushPromises()
    expect(api.newPictures).toHaveBeenCalledWith('p-1')
    expect(w.find('.levels .secret').text()).toBe('⭐🥁☕')
  })

  it('shows a new card\'s pictures once it is made', async () => {
    const w = await home({ roles: ['teacher'], learners: [] })
    const baraka = { ...AMANI, id: 2, nickname: 'Baraka', pictures: ['ball', 'house', 'banana'] }
    await w.findComponent({ name: 'NewLearner' }).vm.$emit('created', baraka)
    expect(w.find('.made').text()).toContain("Baraka's card is ready")
    expect(w.find('.made .secret').text()).toBe('⚽🏠🍌')
    expect(w.findAll('.levels li')).toHaveLength(1)
  })

  it('is not for the hub admin', async () => {
    const w = await home({ roles: ['hub'] })
    expect(w.find('.cards').exists()).toBe(false)
  })

  it("lets the teacher set the class this device's card screen shows", async () => {
    api.classes.mockResolvedValue([
      { id: 1, name: 'Grade 1' },
      { id: 2, name: 'Grade 2' },
    ])
    const w = await home({ roles: ['teacher'] })
    const select = w.find('.device-class select')
    expect(select.element.value).toBe('1')
    await select.setValue('2')
    await flushPromises()
    expect(localStorage.getItem('arcx-class')).toBe('2')
  })
})

describe('GrownUpsHome tablets and phones switch', () => {
  const row = (w) => w.findAll('.status .row').find((r) => r.text().includes('Tablets and phones'))
  const OFF = { on: false, saved: false, addresses: [] }

  it('lets the hub admin switch it on, from the next start', async () => {
    api.network.mockResolvedValue(OFF)
    api.setNetwork.mockResolvedValue({ on: false, saved: true, addresses: [] })
    const w = await home({ roles: ['hub'] })
    expect(row(w).find('.state').text()).toBe('This computer only')
    await row(w).find('input[type="checkbox"]').setValue(true)
    await flushPromises()
    expect(api.setNetwork).toHaveBeenCalledWith(true)
    expect(row(w).text()).toContain('Close ARCx and open it again to let them connect.')
  })

  it('shows the addresses to open while tablets can connect', async () => {
    api.network.mockResolvedValue({ on: true, saved: true, addresses: ['http://192.168.1.20:8765/'] })
    const w = await home({ roles: ['hub'] })
    expect(row(w).find('.state').text()).toBe('Can connect')
    expect(row(w).find('.address').text()).toBe('http://192.168.1.20:8765/')
    expect(row(w).find('.restart').exists()).toBe(false)
  })

  it('says why when it can only be changed on the computer itself', async () => {
    api.network.mockResolvedValue(OFF)
    api.setNetwork.mockRejectedValue(new ApiError(403, 'Change this on the computer ARCx runs on.'))
    const w = await home({ roles: ['hub'] })
    await row(w).find('input[type="checkbox"]').setValue(true)
    await flushPromises()
    expect(row(w).find('[role="alert"]').text()).toContain('on the computer ARCx runs on')
  })

  it('is not shown to teachers', async () => {
    api.network.mockResolvedValue(OFF)
    const w = await home({ roles: ['teacher'] })
    expect(api.network).not.toHaveBeenCalled()
    expect(w.text()).not.toContain('Tablets and phones')
  })
})
