// Small wrapper around the backend API. All requests go to /api, which the Vite
// dev server proxies to FastAPI (see vite.config.js).
import { attemptSource } from './device.js'
import { enqueue, flush, startOutbox } from './outbox.js'
import { ref } from 'vue'
import { t } from './i18n.js'

export class ApiError extends Error {
  constructor(status, detail) {
    super(typeof detail === 'string' ? detail : t('app.somethingWrong'))
    this.status = status
    this.detail = detail
  }
}

// The grown-ups' sign-in from unlockHub or setupHub, kept until the browser tab closes
// or they go back to the learners, and what it opens: 'teacher' (teaching screens)
// and/or 'hub' (running the hub). A PIN is always needed (backend/services/pins.py).
const TOKEN_KEY = 'arcx-grown-ups-token'
const ROLES_KEY = 'arcx-grown-ups-roles'
const token = ref(sessionStorage.getItem(TOKEN_KEY))
const roles = ref(JSON.parse(sessionStorage.getItem(ROLES_KEY) ?? '[]'))
export const grownUps = {
  // Reactive: screens show or hide as soon as a PIN is typed, or on signing out.
  get token() {
    return token.value
  },
  set token(value) {
    if (value) sessionStorage.setItem(TOKEN_KEY, value)
    else sessionStorage.removeItem(TOKEN_KEY)
    token.value = value ?? null
  },
  set roles(value) {
    if (value) sessionStorage.setItem(ROLES_KEY, JSON.stringify(value))
    else sessionStorage.removeItem(ROLES_KEY)
    roles.value = value ?? []
  },
  can: (role) => Boolean(token.value) && roles.value.includes(role),
  // Who is signed in, for the screens' labels: 'teacher', 'hub' (the hub admin), 'both',
  // or null when nobody is (such as a token that just ran out).
  who: () =>
    grownUps.can('teacher') && grownUps.can('hub')
      ? 'both'
      : (['teacher', 'hub'].find((r) => grownUps.can(r)) ?? null),
  signOut() {
    grownUps.token = grownUps.roles = null
  },
}

// The learner signed in on this tab (their card and 3 secret pictures), until they
// change learner or the tab reloads. Their token opens only their own lessons.
const LEARNER_KEY = 'arcx-learner-token'
const learnerToken = ref(sessionStorage.getItem(LEARNER_KEY))
export const learnerSignIn = {
  get token() {
    return learnerToken.value
  },
  set token(value) {
    if (value) sessionStorage.setItem(LEARNER_KEY, value)
    else sessionStorage.removeItem(LEARNER_KEY)
    learnerToken.value = value ?? null
  },
  signOut() {
    learnerSignIn.token = null
  },
}

function signIn({ token, roles }) {
  grownUps.token = token
  grownUps.roles = roles
}

async function request(method, path, body) {
  const form = body instanceof FormData // a file upload: the browser sets its own Content-Type
  const headers = body === undefined || form ? {} : { 'Content-Type': 'application/json' }
  const token = grownUps.token ?? learnerSignIn.token
  if (token) headers.Authorization = `Bearer ${token}`
  let res
  try {
    res = await fetch(`/api${path}`, {
      method,
      headers,
      body: body === undefined || form ? body : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, t('app.cantReach'))
  }
  // The token expired or the hub restarted: sign in again next time.
  if (res.status === 401) {
    grownUps.signOut()
    learnerSignIn.signOut()
  }
  if (res.status === 204) return null
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, data?.detail)
  return data
}

// A lesson answer the hub can't take right now waits in the outbox, and the child
// is told it's saved ({ queued: true }). Placement answers aren't queued: each next
// question depends on the last answer.
async function answerOrQueue(path, body) {
  try {
    return await request('POST', path, body)
  } catch (e) {
    if (e.status !== 0) throw e
    enqueue(path, body)
    return { queued: true }
  }
}

const sendQueued = (path, body) => request('POST', path, body)
export const sendOutbox = () => flush(sendQueued)
export const startSendingOutbox = () => startOutbox(sendQueued)

export const api = {
  // The cards to tap: only this device's class, when given.
  listLearners: (classId = null) => request('GET', classId ? `/learners?class_id=${classId}` : '/learners'),
  hubStatus: () => request('GET', '/hub'),
  network: () => request('GET', '/hub/network'),
  setNetwork: (on) => request('PUT', '/hub/network', { on }),
  aiStatus: () => request('GET', '/hub/ai'),
  unlockHub: async (pin) => signIn(await request('POST', '/hub/unlock', { pin })),
  // The first PIN, chosen on the computer ARCx runs on (and teachers' own, if given).
  setupHub: async (pin, teacherPin) =>
    signIn(await request('POST', '/hub/setup', { pin, teacher_pin: teacherPin || null })),
  learnerSignIn: async (learnerId, pictures) => {
    learnerSignIn.token = (await request('POST', `/learners/${learnerId}/sign-in`, { pictures })).token
  },
  newPictures: (learnerId) => request('POST', `/learners/${learnerId}/pictures`),
  createLearner: (nickname, avatar, classId = null) =>
    request('POST', '/learners', { nickname, avatar, class_id: classId }),
  classes: () => request('GET', '/classes'),
  updateClass: (classId, schoolClass) => request('PUT', `/classes/${classId}`, schoolClass),
  plan: (classId) => request('GET', `/classes/${classId}/plan`),
  termReport: (classId, term) =>
    request('GET', `/classes/${classId}/report?term=${encodeURIComponent(term)}`),
  startClassAssessment: (classId, kind, term) =>
    request('POST', `/classes/${classId}/assessments`, { kind, term }),
  packs: () => request('GET', '/packs'),
  hubHealth: () => request('GET', '/hub/health'),
  uploadPack: (file) => {
    const form = new FormData()
    form.append('file', file)
    return request('POST', '/packs', form)
  },
  usbPacks: () => request('GET', '/packs/usb'),
  importUsbPack: (path) => request('POST', '/packs/usb', { path }),
  rollbackPack: (kind) => request('POST', `/packs/${kind}/rollback`),
  usage: (weeks = 8) => request('GET', `/usage?weeks=${weeks}`),
  exports: () => request('GET', '/exports'),
  exportUsbFolders: () => request('GET', '/exports/usb'),
  exportToUsb: (path) => request('POST', '/exports/usb', { path }),
  uploadExport: () => request('POST', '/exports/upload'),
  openAssessment: (learnerId) => request('GET', `/learners/${learnerId}/assessment`),
  answerAssessment: (assessmentId, position, answer) =>
    request('POST', `/assessments/${assessmentId}/answers`, { position, answer }),
  nextSkill: (learnerId) => request('GET', `/learners/${learnerId}/next-skill`),
  newProblem: (skillId, learnerId) =>
    request('POST', '/lesson/problems', { skill_id: skillId, learner_id: learnerId }),
  answer: (problemId, answer) =>
    answerOrQueue(`/lesson/problems/${problemId}/answer`, { answer, ...attemptSource() }),
  homeBatch: (learnerId, count = 15) =>
    request('POST', '/lesson/home-batch', { learner_id: learnerId, count }),
  progress: (learnerId) => request('GET', `/learners/${learnerId}/progress`),
  path: (learnerId) => request('GET', `/learners/${learnerId}/path`),
  startPlacement: (learnerId) => request('POST', `/learners/${learnerId}/placement`),
  answerPlacement: (placementId, problemId, answer) =>
    request('POST', `/placement/${placementId}/answer`, {
      problem_id: problemId,
      answer,
      ...attemptSource(),
    }),
  overview: (classId = null) =>
    request('GET', classId ? `/overview?class_id=${classId}` : '/overview'),
  updateStatus: () => request('GET', '/update'),
  installUpdate: () => request('POST', '/update/install'),
  latestPlacement: (learnerId) => request('GET', `/learners/${learnerId}/placement`),
  ask: (question) => request('POST', '/tutor/ask', { question }),
  explain: (problemId) => request('POST', `/lesson/problems/${problemId}/explain`),
  skills: () => request('GET', '/lesson/skills'),
  mistakes: (skillId) => request('GET', `/lesson/skills/${encodeURIComponent(skillId)}/mistakes`),
  worksheet: (skillId, count = 10) =>
    request('GET', `/lesson/skills/${encodeURIComponent(skillId)}/worksheet?count=${count}`),
  solution: (problemId) => request('GET', `/lesson/problems/${problemId}/solution`),
  hints: (problemId, start) =>
    request('GET', `/lesson/problems/${problemId}/hints?start=${encodeURIComponent(start)}`),
}

// A learner's secret pictures: keys match PICTURES in backend/services/learner_sign_in.py.
export const PICTURES = {
  sun: '☀️',
  star: '⭐',
  tree: '🌳',
  flower: '🌻',
  fish: '🐟',
  bird: '🐦',
  ball: '⚽',
  drum: '🥁',
  cup: '☕',
  car: '🚗',
  house: '🏠',
  banana: '🍌',
}

// The animal pictures a learner can choose. Keys match the backend's AVATARS.
export const AVATARS = {
  lion: '🦁',
  elephant: '🐘',
  giraffe: '🦒',
  zebra: '🦓',
  cheetah: '🐆',
  rhino: '🦏',
  hippo: '🦛',
  monkey: '🐒',
}
