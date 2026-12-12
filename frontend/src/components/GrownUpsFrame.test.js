import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import GrownUpsFrame from './GrownUpsFrame.vue'

const frame = (screen = 'class') =>
  mount(GrownUpsFrame, { props: { screen }, slots: { default: '<p class="page">Page</p>' } })

describe('GrownUpsFrame', () => {
  it('shows the screen inside, with a sidebar to the other grown-ups screens', () => {
    const w = frame()
    expect(w.find('main .page').exists()).toBe(true)
    expect(w.findAll('nav button').map((b) => b.text())).toEqual([
      'This week',
      'Class progress',
      'Term report',
      'School usage',
      'Content packs',
      'Hub health',
      'Teach the class',
      'Station timer',
    ])
  })

  it('marks the open screen for screen readers', () => {
    const w = frame('timer')
    const current = w.findAll('nav button').filter((b) => b.attributes('aria-current') === 'page')
    expect(current.map((b) => b.text())).toEqual(['Station timer'])
  })

  it('moves between screens, and back to the learners', async () => {
    const w = frame()
    await w.findAll('nav button')[6].trigger('click')
    expect(w.emitted('go')).toEqual([['teach']])
    await w.find('.exit').trigger('click')
    expect(w.emitted('exit')).toHaveLength(1)
  })
})
