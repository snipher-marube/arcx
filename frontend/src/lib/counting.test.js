import { describe, expect, it } from 'vitest'
import { THINGS, countOf, pickThing, questionText, spokenQuestion, visualFor } from './counting.js'

describe('pickThing', () => {
  it('always picks the same thing for the same problem', () => {
    expect(pickThing('3f9c2a1b7d4e5f60')).toBe(pickThing('3f9c2a1b7d4e5f60'))
  })

  it('picks different things across problems', () => {
    const picked = new Set(Array.from({ length: 50 }, (_, i) => pickThing(`problem-${i}`).emoji))
    expect(picked.size).toBeGreaterThan(5)
  })

  it('works without a seed', () => {
    expect(THINGS).toContain(pickThing(undefined))
  })
})

describe('countOf', () => {
  const mango = THINGS[0]
  it('uses the right word for one and many', () => {
    expect(countOf(1, mango)).toBe('1 mango')
    expect(countOf(7, mango)).toBe('7 mangoes')
  })
})

describe('questionText', () => {
  it('names the things to count', () => {
    const problem = { id: 'abc', kind: 'count', question: 'Count the objects. How many are there?' }
    expect(questionText(problem)).toBe(`How many ${pickThing('abc').many} are there?`)
  })

  it('leaves other questions as they are', () => {
    expect(questionText({ id: 'abc', kind: 'add', question: '3 + 4 = ?' })).toBe('3 + 4 = ?')
  })
})

describe('visualFor', () => {
  it('shows the things to count, or the coins to add up', () => {
    expect(visualFor({ kind: 'count', operands: [7] })).toEqual({
      type: 'objects',
      params: { count: 7 },
    })
    expect(visualFor({ kind: 'count-money', operands: [1, 10, 5] })).toEqual({
      type: 'coins',
      params: { coins: [1, 10, 5] },
    })
  })

  it('shows the clock to read', () => {
    expect(visualFor({ kind: 'read-clock', operands: [4, 30] })).toEqual({
      type: 'clock',
      params: { hour: 4, minute: 30 },
    })
  })

  it('shows nothing for problems that are only numbers', () => {
    expect(visualFor({ kind: 'add', operands: [3, 4] })).toBeNull()
    expect(visualFor(null)).toBeNull()
  })
})

describe('visualFor shapes', () => {
  it('shows the shape to name', () => {
    expect(visualFor({ kind: 'name-shape', operands: [3, 5] })).toEqual({
      type: 'shape',
      params: { shape: 3, turn: 5 },
    })
  })

  it('shows the shape whose sides or corners to count, but not for a riddle', () => {
    expect(visualFor({ kind: 'count-sides', operands: [4, 2, 1] })).toEqual({
      type: 'shape',
      params: { shape: 4, turn: 2 },
    })
    expect(visualFor({ kind: 'shape-riddle', operands: [4] })).toBeNull()
  })

  it('shows the lines to count, and nothing extra for a number pattern', () => {
    expect(visualFor({ kind: 'count-lines', operands: [5, 6, 1] })).toEqual({
      type: 'lines',
      params: { curved: 5, total: 6 },
    })
    expect(visualFor({ kind: 'pattern', operands: [2, 2, 0, 4] })).toBeNull()
  })

  it('shows the cut shape whose parts to name', () => {
    expect(visualFor({ kind: 'name-parts', operands: [0, 4, 1] })).toEqual({
      type: 'cut-shape',
      params: { shape: 0, parts: 4, equal: 1 },
    })
  })
})

describe('spokenQuestion', () => {
  it('reads the choices after the question', () => {
    const problem = {
      kind: 'day-after',
      question: 'Which day comes after Tuesday?',
      choices: ['Monday', 'Wednesday', 'Friday'],
    }
    expect(spokenQuestion(problem)).toBe(
      'Which day comes after Tuesday? Monday, Wednesday or Friday?',
    )
  })

  it('reads number questions as they are', () => {
    expect(spokenQuestion({ kind: 'add', question: '3 + 4 = ?', choices: [] })).toBe('3 + 4 = ?')
  })
})
