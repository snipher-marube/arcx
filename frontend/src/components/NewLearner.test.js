import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '../lib/api.js'
import NewLearner from './NewLearner.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { createLearner: vi.fn() },
}))

beforeEach(() => vi.resetAllMocks())

async function make(nickname, classId = null) {
  const w = mount(NewLearner, { props: { classId } })
  await w.find('#nickname').setValue(nickname)
  await w.find('form').trigger('submit')
  await flushPromises()
  return w
}

describe('NewLearner', () => {
  it('makes a card with a nickname and an animal, in the chosen class', async () => {
    const created = { id: 2, nickname: 'Baraka', avatar: 'lion', pictures: ['sun', 'fish', 'car'] }
    api.createLearner.mockResolvedValue(created)
    const w = await make('  Baraka ', 2)
    expect(api.createLearner).toHaveBeenCalledWith('Baraka', 'lion', 2)
    expect(w.emitted('created')[0]).toEqual([created])
  })

  it('says kindly when a nickname is taken or not letters', async () => {
    api.createLearner.mockRejectedValue(new ApiError(409, 'taken'))
    let w = await make('Amani')
    expect(w.find('#nickname-error').text()).toContain('That nickname is already used')
    expect(w.find('#nickname').attributes('aria-invalid')).toBe('true')
    api.createLearner.mockRejectedValue(new ApiError(422, 'bad'))
    w = await make('0712345678')
    expect(w.find('#nickname-error').text()).toContain('Use letters only')
  })
})
