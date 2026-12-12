// A batch of problems taken home (backend: POST /api/lesson/home-batch), kept on this
// phone so a learner practises with no hub. Each answer goes into the outbox
// (lib/outbox.js) with when it was given, and reaches the hub on school Wi-Fi.
//
// shortcut: one batch per phone, the latest; a family with two children takes turns.
import { enqueue } from './outbox.js'
import { attemptSource } from './device.js'

const KEY = 'arcx-home-practice'

export const homePractice = {
  // { learner: { public_id, nickname, avatar }, name, problems: [...], done: [ids] } or null
  get() {
    try {
      return JSON.parse(localStorage.getItem(KEY))
    } catch {
      return null
    }
  },
  save(learner, batch) {
    const { public_id, nickname, avatar } = learner
    const kept = { learner: { public_id, nickname, avatar }, name: batch.name, problems: batch.problems, done: [] }
    localStorage.setItem(KEY, JSON.stringify(kept))
  },
  // Every try is sent, as in a lesson at school: the hub counts the first for mastery.
  answer(problem, given) {
    enqueue(`/lesson/problems/${problem.id}/answer`, {
      answer: given,
      ...attemptSource(),
      answered_at: new Date().toISOString(),
    })
  },
  solved(problemId) {
    const kept = homePractice.get()
    if (!kept) return
    kept.done = [...new Set([...kept.done, problemId])]
    localStorage.setItem(KEY, JSON.stringify(kept))
  },
  clear() {
    localStorage.removeItem(KEY)
  },
}
