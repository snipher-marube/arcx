import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import SkillPath from './SkillPath.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { path: vi.fn() },
}))

const LEARNER = { id: 1, public_id: '4f6c1c2e-0000-4000-8000-000000000001', nickname: 'Amani', avatar: 'zebra' }
const s = (id, grade, status, substrand = 'addition') => ({ id, name: id, grade, substrand, status })

async function show(path) {
  api.path.mockResolvedValue(path)
  const w = mount(SkillPath, { props: { learner: LEARNER } })
  await flushPromises()
  return w
}

beforeEach(() => vi.resetAllMocks())

describe('SkillPath', () => {
  it('shows skills grade by grade, with stars, the learner where they are, and what is next', async () => {
    const w = await show({
      skills: [s('a', 1, 'mastered'), s('b', 1, 'practising'), s('c', 2, 'not-started', 'shapes')],
      working_on: 'b',
    })
    expect(api.path).toHaveBeenCalledWith(LEARNER.public_id)
    expect(w.findAll('h2').map((h) => h.text())).toEqual(['Grade 1', 'Grade 2'])
    const stones = w.findAll('.stone')
    expect(stones.map((li) => li.find('.mark').text())).toEqual(['⭐', '🦓', ''])
    expect(stones[0].text()).toContain('learned')
    expect(stones[1].classes()).toContain('here')
    expect(stones[1].text()).toContain('You are here')
    expect(stones[2].text()).toContain('🔺')
    expect(stones[2].text()).toContain('not yet')
    expect(w.text()).toContain('You have learned 1 skill!')
  })

  it('encourages a learner with no stars yet, and cheers when everything is learned', async () => {
    let w = await show({ skills: [s('a', 1, 'not-started')], working_on: 'a' })
    expect(w.text()).toContain('Your first one is coming')
    w = await show({ skills: [s('a', 1, 'mastered'), s('b', 1, 'mastered')], working_on: null })
    expect(w.text()).toContain('You have learned 2 skills!')
    expect(w.text()).toContain('You have learned every skill!')
  })

  it('goes back to the lesson', async () => {
    const w = await show({ skills: [], working_on: null })
    await w.find('button').trigger('click')
    expect(w.emitted('back')).toHaveLength(1)
  })
})
