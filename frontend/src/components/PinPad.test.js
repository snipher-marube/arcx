import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '../lib/api.js'
import PinPad from './PinPad.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { unlockHub: vi.fn() },
}))

beforeEach(() => vi.resetAllMocks())

async function submit(pin) {
  const w = mount(PinPad)
  await w.find('input').setValue(pin)
  await w.find('form').trigger('submit')
  await flushPromises()
  return w
}

describe('PinPad', () => {
  it('unlocks with the right PIN, keeping a leading zero', async () => {
    api.unlockHub.mockResolvedValue(undefined)
    const w = await submit('0123')
    expect(api.unlockHub).toHaveBeenCalledWith('0123')
    expect(w.emitted('unlocked')).toHaveLength(1)
  })

  it('says so and clears the field when the PIN is wrong', async () => {
    api.unlockHub.mockRejectedValue(new ApiError(401, 'That PIN is not right.'))
    const w = await submit('9999')
    expect(w.find('[role="alert"]').text()).toBe('That PIN is not right. Try again.')
    expect(w.find('input').element.value).toBe('')
    expect(w.emitted('unlocked')).toBeUndefined()
  })

  it('shows how long to wait after too many wrong PINs', async () => {
    api.unlockHub.mockRejectedValue(new ApiError(429, 'Too many wrong PINs. Try again in 60 seconds.'))
    const w = await submit('9999')
    expect(w.find('[role="alert"]').text()).toContain('60 seconds')
  })
})
