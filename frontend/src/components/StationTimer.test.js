import { mount } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { speak } from '../lib/speech.js'
import StationTimer from './StationTimer.vue'

vi.mock('../lib/speech.js', () => ({ speak: vi.fn() }))

const button = (w, text) => w.findAll('button').find((b) => b.text().includes(text))

async function started(groups = 3, minutes = 5) {
  const w = mount(StationTimer)
  const choose = (i, value) => w.findAll('select')[i].find(`option[value="${value}"]`).setSelected()
  await choose(0, groups)
  await choose(1, minutes)
  await w.find('form').trigger('submit')
  return w
}

async function wait(ms) {
  vi.advanceTimersByTime(ms)
  await Promise.resolve()
}

beforeEach(() => {
  vi.useFakeTimers()
  vi.resetAllMocks()
})
afterEach(() => vi.useRealTimers())

describe('StationTimer', () => {
  it("starts with the first group's turn, said aloud", async () => {
    const w = await started()
    expect(w.find('.who').text()).toBe('Group 1, your turn')
    expect(w.find('.clock').text()).toBe('5:00')
    expect(w.find('.next').text()).toBe('Next: Group 2')
    expect(speak).toHaveBeenCalledWith('Group 1, your turn.', { force: true })
  })

  it('counts down, then calls the next group and starts again', async () => {
    const w = await started()
    await wait(61_000)
    expect(w.find('.clock').text()).toBe('3:59')
    await wait(239_000) // 5 minutes in all
    expect(w.find('.who').text()).toBe('Group 2, your turn')
    expect(w.find('.clock').text()).toBe('5:00')
    expect(speak).toHaveBeenLastCalledWith("Time's up. Group 2, your turn.", { force: true })
  })

  it('goes back to the first group after the last', async () => {
    const w = await started(2)
    await button(w, 'Next group').trigger('click')
    expect(w.find('.next').text()).toBe('Next: Group 1')
    await button(w, 'Next group').trigger('click')
    expect(w.find('.who').text()).toBe('Group 1, your turn')
  })

  it('pauses and carries on from the same time', async () => {
    const w = await started()
    await wait(30_000)
    await button(w, 'Pause').trigger('click')
    await wait(10 * 60_000)
    expect(w.find('.clock').text()).toBe('4:30')
    expect(w.find('.who').text()).toBe('Group 1, your turn')
    await button(w, 'Carry on').trigger('click')
    await wait(30_000)
    expect(w.find('.clock').text()).toBe('4:00')
  })

  it('stops back to the settings, and goes back', async () => {
    const w = await started()
    await button(w, 'Stop').trigger('click')
    expect(w.find('form').exists()).toBe(true)
    await wait(10 * 60_000)
    expect(speak).toHaveBeenCalledTimes(1) // no more turns after Stop
    await button(w, 'Back').trigger('click')
    expect(w.emitted('back')).toHaveLength(1)
  })

  it('calls groups by the names the teacher typed, and blank ones by number', async () => {
    const w = mount(StationTimer)
    const inputs = w.findAll('.names input')
    expect(inputs).toHaveLength(4)
    await inputs[0].setValue('Lions')
    await inputs[1].setValue('  ')
    await inputs[2].setValue('Zebras')
    await w.find('form').trigger('submit')
    expect(w.find('.who').text()).toBe('Lions, your turn')
    expect(w.find('.next').text()).toBe('Next: Group 2')
    expect(speak).toHaveBeenCalledWith('Lions, your turn.', { force: true })
    await button(w, 'Next group').trigger('click')
    await button(w, 'Next group').trigger('click')
    expect(speak).toHaveBeenLastCalledWith("Time's up. Zebras, your turn.", { force: true })
  })
})
