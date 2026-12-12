import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import ExportPanel from './ExportPanel.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: {
    exports: vi.fn(),
    exportUsbFolders: vi.fn(),
    exportToUsb: vi.fn(),
    uploadExport: vi.fn(),
  },
}))

const ON = { off: null, waiting: 8, can_upload: true, hub_key: 'aHViLWtleQ==' }

async function mountPanel() {
  const w = mount(ExportPanel)
  await flushPromises()
  return w
}
const button = (w, text) => w.findAll('button').find((b) => b.text().includes(text))

describe('ExportPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.exports.mockResolvedValue(ON)
  })

  it('says sending is off, with no buttons, when the hub is not set up for it', async () => {
    api.exports.mockResolvedValue({ off: 'off', waiting: 0, can_upload: false })
    const w = await mountPanel()
    expect(w.text()).toContain('switched off on this hub')
    expect(w.findAll('button')).toHaveLength(0)
  })

  it('says when the county key is missing', async () => {
    api.exports.mockResolvedValue({ off: 'no-county-key', waiting: 0, can_upload: false })
    expect((await mountPanel()).text()).toContain("doesn't have the county's key")
  })

  it('saves on a chosen USB stick and says how many totals went', async () => {
    api.exportUsbFolders.mockResolvedValue(['/media/head/USB'])
    api.exportToUsb.mockResolvedValue({ summaries: 8, file: '/media/head/USB/arcx.arcxexport' })
    const w = await mountPanel()
    expect(w.text()).toContain('8 weekly class totals are waiting')
    expect(w.find('.key code').text()).toBe('aHViLWtleQ==') // for the county to register
    await button(w, 'Save on a USB stick').trigger('click')
    await flushPromises()
    api.exports.mockResolvedValue({ ...ON, waiting: 0 })
    await button(w, 'Save here').trigger('click')
    await flushPromises()
    expect(api.exportToUsb).toHaveBeenCalledWith('/media/head/USB')
    expect(w.find('[role="status"]').text()).toBe('Saved 8 totals to the USB stick.')
    expect(w.text()).toContain('Nothing new to send.')
  })

  it('uploads, and shows the hub\'s reason when it fails', async () => {
    api.uploadExport.mockRejectedValue(new Error("Couldn't reach the county service"))
    const w = await mountPanel()
    await button(w, 'Upload now').trigger('click')
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain("Couldn't reach")
  })

  it('has no upload button without a county address', async () => {
    api.exports.mockResolvedValue({ ...ON, can_upload: false })
    expect(button(await mountPanel(), 'Upload now')).toBeUndefined()
  })
})
