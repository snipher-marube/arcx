import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import HubHealthView from './HubHealthView.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { hubHealth: vi.fn() },
}))

const HEALTH = {
  version: '0.21.0',
  started_at: '2027-01-10T08:00:00+00:00',
  uptime_seconds: 86400 + 3 * 3600 + 60,
  packs: [{ kind: 'content', id: 'kenya-g1', version: '1.1.0' }],
  storage: { free_bytes: 12.3e9, total_bytes: 32e9, database_bytes: 4.2e6 },
  battery: { percent: 80, charging: true },
  last_export: null,
}

async function mountHealth() {
  const w = mount(HubHealthView)
  await flushPromises()
  return w
}
const shown = (w) =>
  Object.fromEntries(w.findAll('dt').map((dt, i) => [dt.text(), w.findAll('dd')[i].text()]))

describe('HubHealthView', () => {
  beforeEach(() => {
    vi.resetAllMocks()
    api.hubHealth.mockResolvedValue(HEALTH)
  })

  it('shows how the hub is doing', async () => {
    expect(shown(await mountHealth())).toEqual({
      'ARCx version': '0.21.0',
      'Running for': '1 day, 3 h',
      Lessons: 'kenya-g1 1.1.0',
      Recordings: 'What came with the app',
      'App updates': 'What came with the app',
      Storage: '12.3 GB free of 32.0 GB (learner data: 4 MB)',
      Battery: '80%, charging',
      'Last sent to the county': 'Never',
    })
  })

  it('says when there is no battery, and warns when space is low', async () => {
    api.hubHealth.mockResolvedValue({
      ...HEALTH,
      uptime_seconds: 120,
      battery: null,
      storage: { ...HEALTH.storage, free_bytes: 2e9 },
    })
    const w = await mountHealth()
    expect(shown(w)['Running for']).toBe('2 minutes')
    expect(shown(w).Battery).toBe('No battery: on mains power')
    expect(w.find('[role="status"]').text()).toContain('nearly full')
  })

  it('shows an error with a way to try again', async () => {
    api.hubHealth.mockRejectedValueOnce(new Error('The hub is not answering'))
    const w = await mountHealth()
    expect(w.find('[role="alert"]').text()).toContain('The hub is not answering')
    await w.find('[role="alert"] button').trigger('click')
    await flushPromises()
    expect(w.find('dl').exists()).toBe(true)
  })
})
