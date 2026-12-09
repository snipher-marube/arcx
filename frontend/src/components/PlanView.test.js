import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { api } from '../lib/api.js'
import PlanView from './PlanView.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { classes: vi.fn(), plan: vi.fn() },
}))

const GROUP = {
  skill_id: 'count-to-20',
  skill_name: 'Count objects to 20',
  learner_ids: [1, 2],
  learners: [
    { id: 1, nickname: 'Amani', avatar: 'lion' },
    { id: 2, nickname: 'Baraka', avatar: null },
  ],
  mistake_id: 'teen-reversed',
  mistake_learner_ids: [1, 2],
  sentence: '2 learners are learning Count objects to 20. 2 of them keep making the same mistake.',
  activities: [
    { kind: 'teach-the-class', text: null },
    { kind: 'worksheet', text: null },
    { kind: 'class-activity', text: 'Hold up one bundle of ten and 7 loose sticks.' },
  ],
}

async function mountPlan(props = {}) {
  const wrapper = mount(PlanView, { props })
  await flushPromises()
  return wrapper
}

describe('PlanView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
    api.classes.mockResolvedValue([{ id: 1, name: 'My class' }])
    api.plan.mockResolvedValue({ groups: [GROUP] })
  })

  it('plans for the only class on a single-class install', async () => {
    await mountPlan()
    expect(api.plan).toHaveBeenCalledWith(1)
  })

  it('plans for the chosen class when there are several', async () => {
    const wrapper = await mountPlan({ schoolClass: { id: 4, name: 'Grade 2 East' } })
    expect(api.classes).not.toHaveBeenCalled()
    expect(api.plan).toHaveBeenCalledWith(4)
    expect(wrapper.find('h1').text()).toBe('This week: Grade 2 East')
  })

  it('shows each group: skill, sentence, learners and its class activity', async () => {
    const wrapper = await mountPlan()
    const group = wrapper.find('.group')
    expect(group.find('h2').text()).toBe('Count objects to 20')
    expect(group.find('.sentence').text()).toBe(GROUP.sentence)
    expect(group.findAll('.learners li').map((li) => li.text())).toEqual(['🦁 Amani', '🙂 Baraka'])
    expect(group.find('.activity p').text()).toBe('Hold up one bundle of ten and 7 loose sticks.')
  })

  it('one tap starts Teach the class on the group skill, another opens its worksheet', async () => {
    const wrapper = await mountPlan()
    const [teach, worksheet] = wrapper.findAll('.actions button')
    await teach.trigger('click')
    await worksheet.trigger('click')
    expect(wrapper.emitted('teach')).toEqual([
      [{ skillId: 'count-to-20' }],
      [{ skillId: 'count-to-20', worksheet: true }],
    ])
  })

  it('a group with no shared mistake has no class activity', async () => {
    api.plan.mockResolvedValue({ groups: [{ ...GROUP, mistake_id: null, activities: GROUP.activities.slice(0, 2) }] })
    const wrapper = await mountPlan()
    expect(wrapper.find('.activity').exists()).toBe(false)
  })

  it('says so when there is nothing to plan', async () => {
    api.plan.mockResolvedValue({ groups: [] })
    const wrapper = await mountPlan()
    expect(wrapper.find('.empty').text()).toContain('Nothing to plan yet')
  })

  it('shows an error when the plan cannot load', async () => {
    api.plan.mockRejectedValue(new Error('Unlock the grown-ups section first'))
    const wrapper = await mountPlan()
    expect(wrapper.find('[role="alert"]').text()).toBe('Unlock the grown-ups section first')
  })
})
