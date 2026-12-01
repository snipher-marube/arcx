import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '../lib/api.js'
import UpdateNotice from './UpdateNotice.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { updateStatus: vi.fn(), installUpdate: vi.fn() },
}))

const AVAILABLE = {
  version: '0.2.0',
  page_url: 'https://github.com/o/r/releases/tag/v0.2.0',
  download_url: 'https://github.com/o/r/releases/download/v0.2.0/MathTutorSetup-0.2.0.exe',
}
const install = (state, percent = null, message = null) => ({ state, percent, message })
const status = (over = {}) => ({
  current: '0.1.1',
  available: AVAILABLE,
  can_install: true,
  install: install('idle'),
  ...over,
})

const reload = vi.fn()
const realLocation = window.location

beforeEach(() => {
  vi.resetAllMocks()
  vi.useFakeTimers()
  Object.defineProperty(window, 'location', { value: { reload }, configurable: true })
})
afterEach(() => {
  vi.useRealTimers()
  Object.defineProperty(window, 'location', { value: realLocation, configurable: true })
})

const notice = (s = status(), props = {}) =>
  mount(UpdateNotice, { props: { status: s, pollEvery: 1000, ...props } })

async function tick() {
  await vi.advanceTimersByTimeAsync(1000)
  await flushPromises()
}

describe('UpdateNotice', () => {
  it('offers "Update now" on the Windows app', () => {
    const w = notice()
    expect(w.text()).toContain('Math Tutor 0.2.0 is available')
    expect(w.find('button').text()).toBe('Update now')
    expect(w.text()).toContain('the tutor closes while it updates')
  })

  it('updates: shows progress, waits while the tutor restarts, then reloads', async () => {
    api.installUpdate.mockResolvedValue({ state: 'downloading' })
    api.updateStatus
      .mockResolvedValueOnce(status({ install: install('downloading', 40) }))
      .mockResolvedValueOnce(status({ install: install('installing', 100) }))
      .mockRejectedValueOnce(new ApiError(0, "Can't reach the tutor."))
      .mockResolvedValueOnce(status({ current: '0.2.0', available: null }))
    const w = notice()
    await w.find('button').trigger('click')
    await flushPromises()
    expect(api.installUpdate).toHaveBeenCalledTimes(1)
    expect(w.find('button').exists()).toBe(false)

    await tick()
    expect(w.text()).toContain('Downloading the update… 40%')
    await tick()
    expect(w.text()).toContain('Installing Math Tutor 0.2.0')
    expect(w.text()).toContain('Keep this page open')
    await tick() // the old version has closed
    expect(w.text()).toContain('Installing Math Tutor 0.2.0')
    expect(reload).not.toHaveBeenCalled()
    await tick() // the new version answers
    expect(reload).toHaveBeenCalledTimes(1)
  })

  it('shows why an update failed and offers to try again', async () => {
    api.installUpdate.mockResolvedValue({ state: 'downloading' })
    api.updateStatus.mockResolvedValue(
      status({ install: install('failed', null, 'The download stopped. Press Update now again.') }),
    )
    const w = notice()
    await w.find('button').trigger('click')
    await flushPromises()
    await tick()
    expect(w.find('[role="alert"]').text()).toBe('The download stopped. Press Update now again.')
    expect(w.find('button').text()).toBe('Update now')
    expect(w.findAll('a').map((a) => a.attributes('href'))).toContain(AVAILABLE.download_url)
  })

  it('shows a refused update', async () => {
    api.installUpdate.mockRejectedValue(new ApiError(409, 'An update is already running.'))
    const w = notice()
    await w.find('button').trigger('click')
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toBe('An update is already running.')
  })

  it('says what to do if the new version takes too long to start', async () => {
    api.updateStatus.mockRejectedValue(new ApiError(0, "Can't reach the tutor."))
    const w = notice(status({ install: install('installing', 100) }), { restartTimeout: 3000 })
    for (let i = 0; i < 5; i++) await tick()
    expect(w.text()).toContain('open it from the Start menu')
    expect(reload).not.toHaveBeenCalled()
  })

  it('carries on watching an update that was already running', async () => {
    api.updateStatus.mockResolvedValue(status({ install: install('downloading', 70) }))
    const w = notice(status({ install: install('downloading', 10) }))
    expect(w.text()).toContain('10%')
    await tick()
    expect(w.text()).toContain('70%')
  })

  it('on Windows without "Update now", links the installer', () => {
    const w = notice(status({ can_install: false }))
    expect(w.find('button').exists()).toBe(false)
    expect(w.find('a').attributes('href')).toBe(AVAILABLE.download_url)
    expect(w.find('code').exists()).toBe(false)
  })

  it('on Linux, gives the apt command', () => {
    const deb = { ...AVAILABLE, download_url: 'https://x/v0.2.0/math-tutor_0.2.0_amd64.deb' }
    const w = notice(status({ can_install: false, available: deb }))
    expect(w.find('code').text()).toBe('sudo apt install ./math-tutor_0.2.0_amd64.deb')
  })
})
