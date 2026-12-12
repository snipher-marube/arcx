import { mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { grownUps } from '../lib/api.js'
import GrownUpsFrame from './GrownUpsFrame.vue'

const frame = (screen = 'class') =>
  mount(GrownUpsFrame, { props: { screen }, slots: { default: '<p class="page">Page</p>' } })

describe('GrownUpsFrame', () => {
  // Signed in with a PIN that opens both parts.
  beforeEach(() => {
    grownUps.token = 'hub.1.sig'
    grownUps.roles = ['teacher', 'hub']
  })
  afterEach(() => grownUps.signOut())

  it('shows the screen inside, with a sidebar to the other grown-ups screens', () => {
    const w = frame()
    expect(w.find('main .page').exists()).toBe(true)
    expect(w.findAll('nav button').map((b) => b.text())).toEqual([
      'Grown-ups home',
      'This week',
      'Class progress',
      'Term report',
      'Teach the class',
      'Station timer',
      'School usage',
      'Content packs',
      'Hub health',
    ])
  })

  it('marks the open screen for screen readers', () => {
    const w = frame('timer')
    const current = w.findAll('nav button').filter((b) => b.attributes('aria-current') === 'page')
    expect(current.map((b) => b.text())).toEqual(['Station timer'])
  })

  it('moves between screens, and back to the learners', async () => {
    const w = frame()
    await w.findAll('nav button')[4].trigger('click')
    expect(w.emitted('go')).toEqual([['teach']])
    await w.find('.exit').trigger('click')
    expect(w.emitted('exit')).toHaveLength(1)
  })

  it('lists only the screens the typed PIN opens', () => {
    grownUps.roles = ['hub']
    expect(frame('usage').findAll('nav button').map((b) => b.text())).toEqual([
      'Grown-ups home',
      'School usage',
      'Content packs',
      'Hub health',
    ])
  })
})
