import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import { speak } from '../lib/speech.js'
import WelcomeBack from './WelcomeBack.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { path: vi.fn(), nextSkill: vi.fn() },
}))
vi.mock('../lib/speech.js', async (importOriginal) => ({ ...(await importOriginal()), speak: vi.fn() }))

const ZAWADI = { id: 3, public_id: '4f6c1c2e-0000-4000-8000-000000000003', nickname: 'Zawadi', avatar: 'hippo' }
const skill = (id, name, status) => ({ id, name, grade: 1, substrand: 'Addition', status })
const PATH = {
  skills: [
    skill('count-to-10', 'Count to 10', 'mastered'),
    skill('add-within-10', 'Add within 10', 'mastered'),
    skill('make-10', 'Make 10', 'in-progress'),
  ],
  working_on: 'make-10',
}
const next = (review, name) => ({ skill_id: 'x', name, grade: 1, status: 'mastered', review, reason: '' })
const welcome = async () => {
  const w = mount(WelcomeBack, { props: { learner: ZAWADI } })
  await flushPromises()
  return w
}

beforeEach(() => {
  vi.resetAllMocks()
  api.path.mockResolvedValue(PATH)
  api.nextSkill.mockResolvedValue(next(false, 'Make 10'))
})

describe('WelcomeBack', () => {
  it("greets the learner with their stars and today's skill, read aloud", async () => {
    const w = await welcome()
    expect(w.find('h1').text()).toBe('Welcome back, Zawadi!')
    expect(w.findAll('.stars span')).toHaveLength(2)
    expect(w.text()).toContain('You have learned 2 skills!')
    expect(w.text()).toContain('Today: Make 10.')
    expect(w.text()).not.toContain('warm-up')
    expect(speak).toHaveBeenCalledWith('Welcome back, Zawadi! You have learned 2 skills! ⭐ Today: Make 10.')
  })

  it('says a due review comes first, as the warm-up', async () => {
    api.nextSkill.mockResolvedValue(next(true, 'Count to 10'))
    const w = await welcome()
    expect(w.text()).toContain('First, a quick warm-up: Count to 10.')
    expect(w.text()).toContain('Today: Make 10.')
  })

  it('encourages a learner with no stars yet', async () => {
    api.path.mockResolvedValue({ ...PATH, skills: PATH.skills.map((s) => ({ ...s, status: 'not-started' })) })
    const w = await welcome()
    expect(w.find('.stars').exists()).toBe(false)
    expect(w.text()).toContain('Your first one is coming!')
  })

  it('still says hello when the hub cannot be reached', async () => {
    api.path.mockRejectedValue(new Error('offline'))
    const w = await welcome()
    expect(w.find('h1').text()).toBe('Welcome back, Zawadi!')
    expect(speak).toHaveBeenCalledWith('Welcome back, Zawadi!')
  })

  it("goes to the lesson with one tap, or back to the cards", async () => {
    const w = await welcome()
    await w.findAll('button').find((b) => b.text() === "Let's go →").trigger('click')
    expect(w.emitted('done')).toHaveLength(1)
    await w.findAll('button').find((b) => b.text() === 'Change learner').trigger('click')
    expect(w.emitted('change-learner')).toHaveLength(1)
  })
})
