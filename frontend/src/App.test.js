import { flushPromises, mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App.vue'
import GrownUpsFrame from './components/GrownUpsFrame.vue'
import { api, grownUps, learnerSignIn } from './lib/api.js'
import { needsPlacement } from './lib/placement.js'

vi.mock('./lib/placement.js', () => ({ needsPlacement: vi.fn() }))
vi.mock('./lib/api.js', async (importOriginal) => ({
  ...(await importOriginal()),
  api: { openAssessment: vi.fn() },
}))

const AMANI = { id: 1, public_id: '4f6c1c2e-0000-4000-8000-000000000001', nickname: 'Amani', avatar: 'zebra' }
// The screens are tested on their own; here we only check which one shows.
const stubs = {
  LearnerPicker: { template: '<div class="picker" />', emits: ['chosen', 'grown-ups'] },
  GrownUpsSignIn: { template: '<div class="sign-in" />', emits: ['signed-in', 'exit'] },
  GrownUpsHome: {
    template: '<div class="home" />',
    emits: ['check-level', 'plan', 'class-progress', 'report', 'usage', 'packs', 'health', 'teach', 'timer'],
  },
  AssessmentView: {
    template: '<div class="assessment" />',
    props: ['learner', 'assessment'],
    emits: ['done', 'change-learner'],
  },
  ReportView: { template: '<div class="report" />', props: ['schoolClass'] },
  UsageView: { template: '<div class="usage" />' },
  PacksView: { template: '<div class="packs" />' },
  PlacementView: { template: '<div class="placement" />', emits: ['done', 'change-learner'] },
  WelcomeBack: { template: '<div class="welcome" />', emits: ['done', 'change-learner'] },
  LessonView: { template: '<div class="lesson" />', emits: ['change-learner'] },
  ClassView: { template: '<div class="class" />', props: ['schoolClass'], emits: ['teach'] },
  TeachView: { template: '<div class="teach" />', props: ['start'] },
  StationTimer: { template: '<div class="timer" />' },
}
const app = () => mount(App, { global: { stubs } })
const screen = (w) =>
  ['picker', 'sign-in', 'home', 'assessment', 'placement', 'welcome', 'lesson', 'class', 'report', 'usage', 'packs', 'teach', 'timer'].find((s) => w.find(`.${s}`).exists())

// From the card screen, through the grown-ups' sign-in, to their home.
async function signIn(w) {
  w.findComponent(stubs.LearnerPicker).vm.$emit('grown-ups')
  await flushPromises()
  w.findComponent(stubs.GrownUpsSignIn).vm.$emit('signed-in')
  await flushPromises()
  return w.findComponent(stubs.GrownUpsHome)
}

beforeEach(() => {
  vi.resetAllMocks()
  api.openAssessment.mockResolvedValue(null)
})

describe('App screens', () => {
  it('sends a new learner to the placement check, then the lesson', async () => {
    needsPlacement.mockResolvedValue(true)
    const w = app()
    w.findComponent(stubs.LearnerPicker).vm.$emit('chosen', AMANI)
    await flushPromises()
    expect(needsPlacement.mock.calls[0][1]).toBe(AMANI.public_id)
    expect(screen(w)).toBe('placement')
    w.findComponent(stubs.PlacementView).vm.$emit('done')
    await flushPromises()
    expect(screen(w)).toBe('lesson')
  })

  it('welcomes a returning learner back, then starts the lesson', async () => {
    needsPlacement.mockResolvedValue(false)
    const w = app()
    w.findComponent(stubs.LearnerPicker).vm.$emit('chosen', AMANI)
    await flushPromises()
    expect(screen(w)).toBe('welcome')
    w.findComponent(stubs.WelcomeBack).vm.$emit('done')
    await flushPromises()
    expect(screen(w)).toBe('lesson')
    w.findComponent(stubs.LessonView).vm.$emit('change-learner')
    await flushPromises()
    expect(screen(w)).toBe('picker')
  })

  it('gives a learner the assessment their teacher started, then carries on as usual', async () => {
    const assessment = { id: 7, items: [] }
    api.openAssessment.mockResolvedValueOnce(assessment).mockResolvedValueOnce(null)
    needsPlacement.mockResolvedValue(false)
    const w = app()
    w.findComponent(stubs.LearnerPicker).vm.$emit('chosen', AMANI)
    await flushPromises()
    expect(api.openAssessment).toHaveBeenCalledWith(AMANI.public_id)
    expect(screen(w)).toBe('assessment')
    expect(w.findComponent(stubs.AssessmentView).props('assessment')).toEqual(assessment)
    w.findComponent(stubs.AssessmentView).vm.$emit('done')
    await flushPromises()
    expect(screen(w)).toBe('welcome')
  })

  it('opens the term report for the class chosen on the grown-ups home', async () => {
    const w = app()
    const home = await signIn(w)
    home.vm.$emit('report', { id: 2, name: 'Grade 2' })
    await flushPromises()
    expect(w.findComponent(stubs.ReportView).props('schoolClass')).toEqual({ id: 2, name: 'Grade 2' })
  })

  it('opens school usage from the grown-ups home', async () => {
    const w = app()
    const home = await signIn(w)
    home.vm.$emit('usage')
    await flushPromises()
    expect(screen(w)).toBe('usage')
  })

  it('opens content packs from the grown-ups home', async () => {
    const w = app()
    const home = await signIn(w)
    home.vm.$emit('packs')
    await flushPromises()
    expect(screen(w)).toBe('packs')
  })

  it('lets a teacher re-run the check from the grown-ups home', async () => {
    const w = app()
    const home = await signIn(w)
    home.vm.$emit('check-level', AMANI)
    await flushPromises()
    expect(screen(w)).toBe('placement')
    expect(needsPlacement).not.toHaveBeenCalled()
  })

  it('stays on the grown-ups home and shows the error if the backend is unreachable', async () => {
    needsPlacement.mockRejectedValue(new Error("Can't reach the tutor."))
    const w = app()
    w.findComponent(stubs.LearnerPicker).vm.$emit('chosen', AMANI)
    await flushPromises()
    expect(screen(w)).toBe('picker')
    expect(w.find('[role="alert"]').text()).toBe("Can't reach the tutor.")
  })

  it('opens class progress for the class chosen on the grown-ups home', async () => {
    const w = app()
    const home = await signIn(w)
    home.vm.$emit('class-progress', { id: 2, name: 'Grade 2' })
    await flushPromises()
    expect(w.findComponent(stubs.ClassView).props('schoolClass')).toEqual({ id: 2, name: 'Grade 2' })
  })

  it('teaches a class group, then goes back to the class view from the sidebar', async () => {
    const w = app()
    const home = await signIn(w)
    home.vm.$emit('class-progress')
    await flushPromises()
    w.findComponent(stubs.ClassView).vm.$emit('teach', { skillId: 'add-within-10' })
    await flushPromises()
    expect(screen(w)).toBe('teach')
    expect(w.findComponent(stubs.TeachView).props('start')).toEqual({ skillId: 'add-within-10' })
    w.findComponent(GrownUpsFrame).vm.$emit('go', 'class')
    await flushPromises()
    expect(screen(w)).toBe('class')
  })

  it('opens Teach the class from the sidebar with no skill chosen', async () => {
    const w = app()
    const home = await signIn(w)
    home.vm.$emit('class-progress')
    await flushPromises()
    w.findComponent(stubs.ClassView).vm.$emit('teach', { skillId: 'add-within-10' })
    await flushPromises()
    w.findComponent(GrownUpsFrame).vm.$emit('go', 'teach')
    await flushPromises()
    expect(w.findComponent(stubs.TeachView).props('start')).toBeNull()
  })

  it('opens the station timer from the grown-ups home, and the sidebar goes back to the learners', async () => {
    const w = app()
    const home = await signIn(w)
    home.vm.$emit('timer')
    await flushPromises()
    expect(screen(w)).toBe('timer')
    w.findComponent(GrownUpsFrame).vm.$emit('exit')
    await flushPromises()
    expect(screen(w)).toBe('picker')
  })

  it('signs grown-ups in on their own page, and out when they go back to the learners', async () => {
    const w = app()
    expect(screen(w)).toBe('picker')
    w.findComponent(stubs.LearnerPicker).vm.$emit('grown-ups')
    await flushPromises()
    expect(screen(w)).toBe('sign-in')
    w.findComponent(stubs.GrownUpsSignIn).vm.$emit('exit')
    await flushPromises()
    expect(screen(w)).toBe('picker')
    await signIn(w)
    grownUps.token = 'teacher.1.sig'
    grownUps.roles = ['teacher']
    expect(screen(w)).toBe('home')
    w.findComponent(GrownUpsFrame).vm.$emit('exit')
    await flushPromises()
    expect(screen(w)).toBe('picker')
    expect(grownUps.token).toBeNull()
    expect(grownUps.can('teacher')).toBe(false)
  })

  it('brings a teacher back to their screens after re-running a learner\'s check', async () => {
    const w = app()
    const home = await signIn(w)
    grownUps.token = 'teacher.1.sig'
    grownUps.roles = ['teacher']
    home.vm.$emit('check-level', AMANI)
    await flushPromises()
    expect(screen(w)).toBe('placement')
    w.findComponent(stubs.PlacementView).vm.$emit('done')
    await flushPromises()
    expect(screen(w)).toBe('home')
    expect(grownUps.token).toBe('teacher.1.sig')
    grownUps.signOut()
  })

  it('signs the learner out when the cards show again', async () => {
    needsPlacement.mockResolvedValue(false)
    const w = app()
    learnerSignIn.token = 'learner.p-1.1.sig'
    w.findComponent(stubs.LearnerPicker).vm.$emit('chosen', AMANI)
    await flushPromises()
    expect(learnerSignIn.token).toBe('learner.p-1.1.sig')
    w.findComponent(stubs.WelcomeBack).vm.$emit('change-learner')
    await flushPromises()
    expect(learnerSignIn.token).toBeNull()
  })
})
