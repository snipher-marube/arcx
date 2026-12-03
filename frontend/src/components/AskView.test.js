import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ApiError, api } from '../lib/api.js'
import AskView from './AskView.vue'

vi.mock('../lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { ask: vi.fn() },
}))

const askButton = (w) => w.findAll('button').find((b) => b.text() === 'Ask')

async function ask(w, text) {
  await w.find('input').setValue(text)
  await w.find('form').trigger('submit')
}

beforeEach(() => vi.resetAllMocks())

describe('AskView', () => {
  it("shows the helper's reply, with the question it answers", async () => {
    let answer
    api.ask.mockReturnValue(new Promise((resolve) => (answer = resolve)))
    const w = mount(AskView)
    expect(askButton(w).attributes('disabled')).toBeDefined() // nothing typed yet
    await ask(w, '  7 + 5 ')
    expect(w.text()).toContain('Thinking')
    expect(askButton(w).attributes('disabled')).toBeDefined() // one question at a time
    answer({ reply: '7 + 5 = 12. The answer is 12.' })
    await flushPromises()
    expect(api.ask).toHaveBeenCalledWith('7 + 5')
    expect(w.find('.asked').text()).toBe('7 + 5')
    expect(w.find('.reply .text').text()).toBe('7 + 5 = 12. The answer is 12.')
    expect(w.find('input').element.value).toBe('') // ready for the next one
  })

  it('shows only the reply, never the unchecked explanation', async () => {
    api.ask.mockResolvedValue({ reply: "I can't check that one yet.", explanation: '7 + 5 = 13' })
    const w = mount(AskView)
    await ask(w, '7 + 5')
    await flushPromises()
    expect(w.text()).toContain("I can't check that one yet.")
    expect(w.text()).not.toContain('13')
  })

  it('fills in an example sum to try', async () => {
    const w = mount(AskView)
    await w.findAll('.examples button')[0].trigger('click')
    expect(w.find('input').element.value).toBe('7 + 5')
  })

  it('says kindly when the helper is off or slow', async () => {
    const w = mount(AskView)
    api.ask.mockRejectedValue(new ApiError(503, 'Ollama is not running'))
    await ask(w, '1 + 1')
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain('Ask your teacher')
    api.ask.mockRejectedValue(new ApiError(504, 'timeout'))
    await ask(w, '1 + 1')
    await flushPromises()
    expect(w.find('[role="alert"]').text()).toContain('took too long')
  })

  it('asks the child never to type personal details', () => {
    expect(mount(AskView).find('#ask-note').text()).toContain('Never type your name')
  })
})
