<script setup>
// The app's screens: choose a learner, then (for a new learner) the placement
// check, then the lesson. From the learner screen, teachers and parents can re-run
// the check, see the whole class's progress, teach the class on one screen, or time
// group turns with the station timer.
import { ref } from 'vue'
import ClassView from './components/ClassView.vue'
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
  <main class="app" :class="{ wide: screen === 'teach' || screen === 'timer' }">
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
    <ClassView
      v-else-if="screen === 'class'"
      :school-class="progressClass"
      @back="screen = 'pick'"
      @teach="((teachStart = $event), (screen = 'teach'))"
    />
    <!-- Back returns to where Teach the class was opened from. -->
    <TeachView
      v-else-if="screen === 'teach'"
      :start="teachStart"
      @back="((screen = teachStart ? 'class' : 'pick'), (teachStart = null))"
    />
    <StationTimer v-else-if="screen === 'timer'" @back="screen = 'pick'" />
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

/* Teach mode and the station timer are shown on a projector or TV: use the width. */
.app.wide {
  inline-size: min(100% - 2rem, 72rem);
}

.error {
  color: var(--try);
  font-weight: 600;
}
</style>
