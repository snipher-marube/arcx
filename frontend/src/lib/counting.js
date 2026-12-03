// Friendly things to count instead of plain dots: fruit, animals and toys a
// Kenyan child knows. Each problem always shows the same thing (picked from its
// id), so the question, the hints and a page reload all match.

export const THINGS = [
  { emoji: '🥭', one: 'mango', many: 'mangoes' },
  { emoji: '🍌', one: 'banana', many: 'bananas' },
  { emoji: '🍊', one: 'orange', many: 'oranges' },
  { emoji: '🍉', one: 'watermelon', many: 'watermelons' },
  { emoji: '🥑', one: 'avocado', many: 'avocados' },
  { emoji: '🐐', one: 'goat', many: 'goats' },
  { emoji: '🐄', one: 'cow', many: 'cows' },
  { emoji: '🐔', one: 'chicken', many: 'chickens' },
  { emoji: '🐟', one: 'fish', many: 'fish' },
  { emoji: '🦋', one: 'butterfly', many: 'butterflies' },
  { emoji: '⚽', one: 'ball', many: 'balls' },
  { emoji: '⭐', one: 'star', many: 'stars' },
]

// A small, stable hash (FNV-1a) so the same seed always picks the same thing.
function hash(text) {
  let h = 0x811c9dc5
  for (const ch of String(text)) {
    h ^= ch.codePointAt(0)
    h = Math.imul(h, 0x01000193) >>> 0
  }
  return h
}

export function pickThing(seed) {
  return THINGS[hash(seed ?? '') % THINGS.length]
}

// "1 mango", "7 mangoes"
export function countOf(n, thing) {
  return `${n} ${n === 1 ? thing.one : thing.many}`
}

// The question to show and read for a problem. A counting problem names the
// things on screen ("How many mangoes are there?") instead of "the objects".
export function questionText(problem) {
  if (problem?.kind !== 'count') return problem?.question ?? ''
  return `How many ${pickThing(problem.id).many} are there?`
}

// The question as it is read aloud. Choices are read too, for children who can't
// read the words on the buttons yet: "... Monday, Wednesday or Friday?"
export function spokenQuestion(problem) {
  const text = questionText(problem)
  const choices = problem?.choices ?? []
  if (choices.length < 2) return text
  return `${text} ${choices.slice(0, -1).join(', ')} or ${choices.at(-1)}?`
}

// The picture a problem needs on screen to be answered at all: the things to
// count, the coins to add up, the shape to look at, or the clock to read. Null for problems that are only words and numbers.
export function visualFor(problem) {
  switch (problem?.kind) {
    case 'count':
      return { type: 'objects', params: { count: problem.operands[0] } }
    case 'count-money':
      return { type: 'coins', params: { coins: problem.operands } }
    case 'name-shape':
      return { type: 'shape', params: { shape: problem.operands[0], turn: problem.operands[1] } }
    case 'count-lines':
      return { type: 'lines', params: { curved: problem.operands[0], total: problem.operands[1] } }
    case 'name-parts':
      return {
        type: 'cut-shape',
        params: { shape: problem.operands[0], parts: problem.operands[1], equal: problem.operands[2] },
      }
    case 'count-sides':
      return { type: 'shape', params: { shape: problem.operands[0], turn: problem.operands[1] } }
    case 'read-clock':
      return { type: 'clock', params: { hour: problem.operands[0], minute: problem.operands[1] } }
    default:
      return null
  }
}
