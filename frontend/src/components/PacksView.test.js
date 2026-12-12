import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import PacksView from './PacksView.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: {
    packs: vi.fn(),
    uploadPack: vi.fn(),
    usbPacks: vi.fn(),
    importUsbPack: vi.fn(),
    rollbackPack: vi.fn(),
  },
}))

const pack = (version) => ({ id: 'kenya-g1', version, languages: ['en'], imported_at: '2027-01-10T08:00:00+00:00' })
const PACKS = {
  app_version: '0.20.0',
  kinds: [
    { kind: 'content', active: pack('1.1.0'), previous: pack('1.0.0') },
    { kind: 'audio', active: null, previous: null },
  ],
}

async function mountPacks() {
  const w = mount(PacksView)
  await flushPromises()
  return w
}
const button = (w, text) => w.findAll('button').find((b) => b.text().includes(text))

describe('PacksView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.packs.mockResolvedValue(PACKS)
  })

  it('shows what is in use for each kind, and what came with the app', async () => {
    const w = await mountPacks()
    const [lessons, recordings] = w.findAll('.kind')
    expect(lessons.find('h2').text()).toBe('Lessons')
    expect(lessons.findAll('dd')[0].text()).toMatch(/^kenya-g1 1\.1\.0, imported /)
    expect(lessons.findAll('dd')[1].text()).toMatch(/^kenya-g1 1\.0\.0/)
    expect(recordings.find('dd').text()).toBe('What came with the app')
    expect(recordings.find('button').exists()).toBe(false) // nothing to go back from
    expect(w.find('.lead').text()).toContain('0.20.0')
  })

  it('says devices get an imported app update when they next load ARCx', async () => {
    api.uploadPack.mockResolvedValue({ kind: 'app', pack: { ...pack('0.21.0'), id: 'arcx-app' } })
    const w = await mountPacks()
    const input = w.find('input[type="file"]')
    Object.defineProperty(input.element, 'files', { value: [new File(['zip'], 'app.arcxpack')] })
    await input.trigger('change')
    await flushPromises()
    expect(w.find('.done').text()).toBe(
      'Imported arcx-app 0.21.0. Each device gets the new app the next time it opens or reloads ARCx.',
    )
  })

  it('imports a chosen file and says so', async () => {
    api.uploadPack.mockResolvedValue({ kind: 'content', pack: pack('1.2.0') })
    const w = await mountPacks()
    const file = new File(['zip'], 'kenya.arcxpack')
    const input = w.find('input[type="file"]')
    Object.defineProperty(input.element, 'files', { value: [file] })
    await input.trigger('change')
    await flushPromises()
    expect(api.uploadPack).toHaveBeenCalledWith(file)
    expect(w.find('.done').text()).toBe('Imported kenya-g1 1.2.0. Lessons use it from now on.')
    expect(api.packs).toHaveBeenCalledTimes(2) // reloaded
  })

  it("shows why a pack wasn't accepted", async () => {
    api.uploadPack.mockRejectedValue(new Error('This pack needs ARCx 99.0.0 or newer (this is 0.20.0).'))
    const w = await mountPacks()
    const input = w.find('input[type="file"]')
    Object.defineProperty(input.element, 'files', { value: [new File(['x'], 'x.arcxpack')] })
    await input.trigger('change')
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain('needs ARCx 99.0.0')
  })

  it('finds packs on a USB stick and imports one', async () => {
    api.usbPacks.mockResolvedValue(['/media/teacher/USB/kenya-g1-1.2.0.arcxpack'])
    api.importUsbPack.mockResolvedValue({ kind: 'content', pack: pack('1.2.0') })
    const w = await mountPacks()
    await button(w, 'Look on USB sticks').trigger('click')
    await flushPromises()
    expect(w.find('.usb span').text()).toBe('kenya-g1-1.2.0.arcxpack')
    await button(w, 'Import').trigger('click')
    await flushPromises()
    expect(api.importUsbPack).toHaveBeenCalledWith('/media/teacher/USB/kenya-g1-1.2.0.arcxpack')
  })

  it('says when no USB packs are found', async () => {
    api.usbPacks.mockResolvedValue([])
    const w = await mountPacks()
    await button(w, 'Look on USB sticks').trigger('click')
    await flushPromises()
    expect(w.text()).toContain('No packs found.')
  })

  it('goes back to the pack before', async () => {
    api.rollbackPack.mockResolvedValue({})
    const w = await mountPacks()
    await button(w, 'Go back to the one before').trigger('click')
    await flushPromises()
    expect(api.rollbackPack).toHaveBeenCalledWith('content')
    expect(w.find('.done').text()).toBe('Gone back. Lessons use it from now on.')
  })
})
