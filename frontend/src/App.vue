<script setup>
// The app's screens: choose a learner, then (for a new learner) the placement
// check, then the lesson. From the learner screen, teachers and parents can re-run
// the check, see the whole class's progress, teach the class on one screen, or time
// group turns with the station timer.
import { ref } from 'vue'
import ClassView from './components/ClassView.vue'
import GrownUpsFrame from './components/GrownUpsFrame.vue'
import LearnerPicker from './components/LearnerPicker.vue'
import LessonView from './components/LessonView.vue'
import PlacementView from './components/PlacementView.vue'
import StationTimer from './components/StationTimer.vue'
import TeachView from './components/TeachView.vue'
import { api } from './lib/api.js'
import { needsPlacement } from './lib/placement.js'
import { setLanguage } from './lib/i18n.js'

const learner = ref(null)
const screen = ref('pick') // 'pick' | 'placement' | 'lesson' | 'class' | 'teach' | 'timer'
const error = ref('')
const teachStart = ref(null) // { skillId, worksheet } when opened from a class group
const progressClass = ref(null) // the class shown in class progress, when there are several
const GROWN_UPS = ['class', 'teach', 'timer']

// From the grown-ups' sidebar. Teach the class opened there starts with no skill.
function go(next) {
  if (next === 'teach') teachStart.value = null
  screen.value = next
}

async function choose(chosen) {
  error.value = ''
  try {
    screen.value = (await needsPlacement(api, chosen.public_id)) ? 'placement' : 'lesson'
    setLanguage(chosen.language)
    learner.value = chosen
  } catch (e) {
    error.value = e.message
  }
}

// From the teachers' and parents' section: re-run the placement check.
function checkLevel(chosen) {
  error.value = ''
  setLanguage(chosen.language)
  learner.value = chosen
  screen.value = 'placement'
}

// The picker and the grown-ups' screens are shared, so they stay in English.
function changeLearner() {
  setLanguage('en')
  learner.value = null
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
    <ClassView
      v-if="screen === 'class'"
      :school-class="progressClass"
      @teach="((teachStart = $event), (screen = 'teach'))"
    />
    <!-- Back returns to where Teach the class was opened from. -->
    <TeachView
      v-else-if="screen === 'teach'"
      :key="teachStart?.skillId ?? 'teach'"
      :start="teachStart"
      @back="((screen = teachStart ? 'class' : 'pick'), (teachStart = null))"
    />
    <StationTimer v-else @back="screen = 'pick'" />
  </GrownUpsFrame>
  <main v-else class="app">
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <PlacementView
      v-if="learner && screen === 'placement'"
      :key="`placement-${learner.id}`"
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
    <LearnerPicker
      v-else
      @chosen="choose"
      @check-level="checkLevel"
      @class-progress="((progressClass = $event ?? null), (screen = 'class'))"
      @teach="screen = 'teach'"
      @timer="screen = 'timer'"
    />
  </main>
</template>

<style scoped>
.app {
  inline-size: min(100% - 2rem, 40rem);
  margin-inline: auto;
  padding-block: 1.6rem 3.2rem;
}

.error {
  color: var(--try);
  font-weight: 600;
}
</style>
