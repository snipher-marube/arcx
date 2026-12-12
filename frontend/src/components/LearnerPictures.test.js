import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '../lib/api.js'
import LearnerPictures from './LearnerPictures.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { learnerSignIn: vi.fn() },
}))

const AMANI = { id: 1, public_id: 'p-1', nickname: 'Amani', avatar: 'zebra' }
const pad = () => mount(LearnerPictures, { props: { learner: AMANI } })
async function tap(w, ...names) {
  for (const name of names) await w.find(`button[aria-label="${name}"]`).trigger('click')
  await flushPromises()
}

beforeEach(() => vi.resetAllMocks())

describe('LearnerPictures', () => {
  it('signs in once 3 pictures are tapped, in order', async () => {
    api.learnerSignIn.mockResolvedValue()
    const w = pad()
    expect(w.text()).toContain('Amani')
    expect(w.findAll('.picture')).toHaveLength(12)
    await tap(w, 'Sun', 'Fish')
    expect(w.findAll('.slot.filled')).toHaveLength(2)
    expect(api.learnerSignIn).not.toHaveBeenCalled()
    await tap(w, 'Car')
    expect(api.learnerSignIn).toHaveBeenCalledWith('p-1', ['sun', 'fish', 'car'])
    expect(w.emitted('signed-in')).toHaveLength(1)
  })

  it('shows how many are tapped, never which', async () => {
    const w = pad()
    await tap(w, 'Banana')
    expect(w.find('.slots').text()).toBe('')
    expect(w.find('.slots').attributes('aria-label')).toBe('1 picture tapped')
  })

  it('says kindly when they are not the pictures, and starts again', async () => {
    api.learnerSignIn.mockRejectedValue(new ApiError(401, 'nope'))
    const w = pad()
    await tap(w, 'Sun', 'Sun', 'Sun')
    expect(w.find('[role="alert"]').text()).toContain('Those are not your pictures')
    expect(w.findAll('.slot.filled')).toHaveLength(0)
    expect(w.emitted('signed-in')).toBeUndefined()
  })

  it('passes on the wait after too many tries', async () => {
    api.learnerSignIn.mockRejectedValue(new ApiError(429, 'Too many tries. Try again in 60 seconds.'))
    const w = pad()
    await tap(w, 'Sun', 'Star', 'Tree')
    expect(w.find('[role="alert"]').text()).toContain('60 seconds')
  })

  it('goes back to the cards for a child who tapped the wrong one', async () => {
    const w = pad()
    await w.findAll('button').find((b) => b.text().includes('Not me')).trigger('click')
    expect(w.emitted('back')).toHaveLength(1)
  })
})
