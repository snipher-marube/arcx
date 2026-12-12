import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '../lib/api.js'
import GrownUpsSignIn from './GrownUpsSignIn.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { hubStatus: vi.fn(), setupHub: vi.fn(), unlockHub: vi.fn() },
}))

async function signIn(needsSetup) {
  api.hubStatus.mockResolvedValue({ pin_required: true, needs_setup: needsSetup })
  const w = mount(GrownUpsSignIn)
  await flushPromises()
  return w
}

async function choose(w, pin, again, teacher = '') {
  await w.find('#new-pin').setValue(pin)
  await w.find('#new-pin-again').setValue(again)
  await w.find('#teacher-pin').setValue(teacher)
  await w.find('form').trigger('submit')
  await flushPromises()
}

beforeEach(() => vi.resetAllMocks())

describe('GrownUpsSignIn', () => {
  it('asks for the PIN once one is chosen', async () => {
    const w = await signIn(false)
    expect(w.find('#grown-ups-pin').exists()).toBe(true)
    expect(w.find('#new-pin').exists()).toBe(false)
    api.unlockHub.mockResolvedValue()
    await w.find('#grown-ups-pin').setValue('2580')
    await w.find('form').trigger('submit')
    await flushPromises()
    expect(api.unlockHub).toHaveBeenCalledWith('2580')
    expect(w.emitted('signed-in')).toHaveLength(1)
  })

  it('on first start, chooses the PIN (and teachers\' own) and signs in', async () => {
    const w = await signIn(true)
    expect(w.find('#grown-ups-pin').exists()).toBe(false)
    api.setupHub.mockResolvedValue()
    await choose(w, '2580', '2580', '4713')
    expect(api.setupHub).toHaveBeenCalledWith('2580', '4713')
    expect(w.emitted('signed-in')).toHaveLength(1)
  })

  it('refuses PINs that differ, or a teachers\' PIN the same as yours', async () => {
    const w = await signIn(true)
    await choose(w, '2580', '2581')
    expect(w.find('[role="alert"]').text()).toContain('different')
    await choose(w, '2580', '2580', '2580')
    expect(w.find('[role="alert"]').text()).toContain("teachers' PIN must be different")
    expect(api.setupHub).not.toHaveBeenCalled()
  })

  it('says why the hub refused, such as choosing it from a tablet', async () => {
    const w = await signIn(true)
    api.setupHub.mockRejectedValue(new ApiError(403, 'Choose the PIN on the computer ARCx runs on.'))
    await choose(w, '2580', '2580')
    expect(w.find('[role="alert"]').text()).toContain('on the computer ARCx runs on')
    expect(w.emitted('signed-in')).toBeUndefined()
  })

  it('goes back to the learners', async () => {
    const w = await signIn(false)
    await w.findAll('button').at(-1).trigger('click')
    expect(w.emitted('exit')).toHaveLength(1)
  })
})
