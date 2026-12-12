<script setup>
// The app's screens: choose a learner, then (for a new learner) the placement
// check, then the lesson. From the learner screen, teachers and parents can re-run
// the check, see this week's plan, see the whole class's progress, teach the class on one screen, or time
// group turns with the station timer.
import { ref, watch } from 'vue'
import AssessmentView from './components/AssessmentView.vue'
import ClassView from './components/ClassView.vue'
import GrownUpsFrame from './components/GrownUpsFrame.vue'
import GrownUpsHome from './components/GrownUpsHome.vue'
import GrownUpsSignIn from './components/GrownUpsSignIn.vue'
import HomePractice from './components/HomePractice.vue'
import LearnerPicker from './components/LearnerPicker.vue'
import LessonView from './components/LessonView.vue'
import PlanView from './components/PlanView.vue'
import PlacementView from './components/PlacementView.vue'
import WelcomeBack from './components/WelcomeBack.vue'
import HubHealthView from './components/HubHealthView.vue'
import PacksView from './components/PacksView.vue'
import ReportView from './components/ReportView.vue'
import UsageView from './components/UsageView.vue'
import StationTimer from './components/StationTimer.vue'
import TeachView from './components/TeachView.vue'
import { api, grownUps, learnerSignIn } from './lib/api.js'
import { needsPlacement } from './lib/placement.js'
import { setLanguage } from './lib/i18n.js'

const learner = ref(null)
const screen = ref('pick') // 'pick' | 'sign-in' | 'grown-ups' | 'assessment' | 'placement' | 'welcome' | 'lesson' | 'plan' | 'class' | 'report' | 'usage' | 'packs' | 'health' | 'teach' | 'timer'
const error = ref('')
const teachStart = ref(null) // { skillId, worksheet } when opened from a group
const progressClass = ref(null) // the class shown in the plan and class progress, when there are several
const assessment = ref(null) // the learner's open term assessment, when a teacher started one
const GROWN_UPS = ['grown-ups', 'plan', 'class', 'report', 'usage', 'packs', 'health', 'teach', 'timer']

// Back with the learners (or a reload), everyone is signed out, so the next child
// finds no one's screens open. Grown-ups are also signed out once a lesson starts.
const rerun = ref(false) // a placement check a teacher re-ran from their screens
watch(
  screen,
  (now) => {
    if (['pick', 'welcome', 'lesson', 'assessment'].includes(now)) grownUps.signOut()
    if (now === 'pick') learnerSignIn.signOut()
  },
  { immediate: true },
)

// From the grown-ups' sidebar. Teach the class opened there starts with no skill.
function go(next) {
  if (next === 'teach') teachStart.value = null
  screen.value = next
}

async function choose(chosen) {
  error.value = ''
  try {
    // A term assessment the teacher started comes first, then a new learner's placement check.
    assessment.value = await api.openAssessment(chosen.public_id)
    if (assessment.value) screen.value = 'assessment'
    // Otherwise a short welcome back, then the lesson.
    else screen.value = (await needsPlacement(api, chosen.public_id)) ? 'placement' : 'welcome'
    setLanguage(chosen.language)
    learner.value = chosen
  } catch (e) {
    error.value = e.message
  }
}

// From the teachers' and parents' section: re-run the placement check.
// The teacher stays signed in for it, and comes back to their screens afterwards.
function checkLevel(chosen) {
  error.value = ''
  setLanguage(chosen.language)
  learner.value = chosen
  rerun.value = true
  screen.value = 'placement'
}

function placementDone() {
  if (!rerun.value) return (screen.value = 'lesson')
  changeLearner()
  screen.value = 'grown-ups' // before the card screen can show: still signed in
}

// The picker and the grown-ups' screens are shared, so they stay in English.
function changeLearner() {
  setLanguage('en')
  learner.value = null
  rerun.value = false
  screen.value = 'pick'
}
</script>

<template>
  <!-- The grown-ups' screens share a frame with a sidebar; the children's don't. -->
  <GrownUpsFrame
    v-if="GROWN_UPS.includes(screen)"
    :screen="screen"
    @go="go"
    @exit="screen = 'pick'"
  >
    <GrownUpsHome
      v-if="screen === 'grown-ups'"
      @check-level="checkLevel"
      @plan="((progressClass = $event ?? null), (screen = 'plan'))"
      @class-progress="((progressClass = $event ?? null), (screen = 'class'))"
      @report="((progressClass = $event ?? null), (screen = 'report'))"
      @usage="screen = 'usage'"
      @packs="screen = 'packs'"
      @health="screen = 'health'"
      @teach="go('teach')"
      @timer="screen = 'timer'"
    />
    <PlanView
      v-else-if="screen === 'plan'"
      :school-class="progressClass"
      @teach="((teachStart = $event), (screen = 'teach'))"
    />
    <ClassView
      v-else-if="screen === 'class'"
      :school-class="progressClass"
      @teach="((teachStart = $event), (screen = 'teach'))"
    />
    <ReportView v-else-if="screen === 'report'" :school-class="progressClass" />
    <UsageView v-else-if="screen === 'usage'" />
    <PacksView v-else-if="screen === 'packs'" />
    <HubHealthView v-else-if="screen === 'health'" />
    <TeachView v-else-if="screen === 'teach'" :key="teachStart?.skillId ?? 'teach'" :start="teachStart" />
    <StationTimer v-else />
  </GrownUpsFrame>
  <main v-else class="app" :class="{ roomy: learner }">
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <AssessmentView
      v-if="learner && assessment && screen === 'assessment'"
      :key="`assessment-${assessment.id}`"
      :learner="learner"
      :assessment="assessment"
      @done="choose(learner)"
      @change-learner="changeLearner"
    />
    <PlacementView
      v-else-if="learner && screen === 'placement'"
      :key="`placement-${learner.id}`"
      :learner="learner"
      @done="placementDone"
      @change-learner="changeLearner"
    />
    <WelcomeBack
      v-else-if="learner && screen === 'welcome'"
      :key="`welcome-${learner.id}`"
      :learner="learner"
      @done="screen = 'lesson'"
      @change-learner="changeLearner"
    />
    <LessonView
      v-else-if="learner && screen === 'lesson'"
      :key="`lesson-${learner.id}`"
      :learner="learner"
      @change-learner="changeLearner"
    />
    <GrownUpsSignIn
      v-else-if="screen === 'sign-in'"
      @signed-in="screen = 'grown-ups'"
      @exit="screen = 'pick'"
    />
    <HomePractice v-else-if="screen === 'home'" @done="screen = 'pick'" />
    <LearnerPicker
      v-else
      @chosen="choose"
      @grown-ups="screen = 'sign-in'"
      @home="screen = 'home'"
    />
  </main>
</template>

<style scoped>
.app {
  inline-size: min(100% - 2rem, 40rem);
  margin-inline: auto;
  padding-block: 1.6rem 3.2rem;
}

/* Laptops: the lesson and the placement check use the width, problem beside pad.
   Everything else in them (intro, My path, Ask) keeps the reading width. */
@media (min-width: 900px) and (orientation: landscape) {
  .app.roomy {
    inline-size: min(100% - 4rem, 68rem);
    padding-block: 0.5rem;
  }
  .app.roomy > :deep(:not(.lesson, .placement, .assessment, .skill-path)),
  .app.roomy :deep(:is(.lesson, .placement, .assessment) > :not(.work, .top)) {
    inline-size: 100%;
    max-inline-size: 40rem;
    margin-inline: auto;
  }
}

.error {
  color: var(--try);
  font-weight: 600;
}
</style>
