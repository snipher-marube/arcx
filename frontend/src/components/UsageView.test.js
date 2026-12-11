import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import UsageView from './UsageView.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { usage: vi.fn(), exports: vi.fn().mockResolvedValue({ off: 'off', waiting: 0, can_upload: false }) },
}))

const USAGE = {
  break_minutes: 5,
  classes: [
    {
      id: 1,
      name: 'Grade 2 East',
      grade: 2,
      learners: 30,
      weeks: [
        { week: '2026-03-09', minutes: 412, sessions: 61, learners: 27 },
        { week: '2026-03-02', minutes: 0, sessions: 0, learners: 0 },
      ],
    },
  ],
}

async function mountUsage() {
  const w = mount(UsageView)
  await flushPromises()
  return w
}

describe('UsageView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.usage.mockResolvedValue(USAGE)
  })

  it('shows each class week by week, newest first', async () => {
    const w = await mountUsage()
    expect(api.usage).toHaveBeenCalledWith(8)
    expect(w.find('h2').text()).toBe('Grade 2 East')
    const rows = w.findAll('tbody tr').map((r) => r.findAll('td').map((c) => c.text()))
    expect(rows).toEqual([
      ['412', '61', '27 of 30'],
      ['0', '0', '0 of 30'],
    ])
    expect(w.find('tbody th').text()).toMatch(/9/)
    expect(w.find('.lead').text()).toContain('no break over 5 minutes')
  })

  it('loads more weeks when asked', async () => {
    const w = await mountUsage()
    await w.find('select').setValue('13')
    await flushPromises()
    expect(api.usage).toHaveBeenLastCalledWith(13)
  })

  it("shows an error when the hub can't be reached", async () => {
    api.usage.mockRejectedValue(new Error("Can't reach the tutor."))
    const w = await mountUsage()
    expect(w.find('[role="alert"]').text()).toBe("Can't reach the tutor.")
  })
})
