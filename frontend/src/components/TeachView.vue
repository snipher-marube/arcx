<script setup>
// Teach mode: the teacher shows one skill's problems to the whole class on one screen
// (a laptop, projector or TV). Children answer on slates or aloud. Problems have no
// learner, so nothing about any child is saved, and their answers can be shown.
import { computed, onMounted, ref } from 'vue'
import { api } from '../lib/api.js'
import { questionText, spokenQuestion, visualFor } from '../lib/counting.js'
import { releaseFocusAfterPointer } from '../lib/focus.js'
import { speak, speechAvailable } from '../lib/speech.js'
import HintPanel from './HintPanel.vue'
import ProblemVisual from './ProblemVisual.vue'

const emit = defineEmits(['back'])

const skills = ref([])
const skill = ref(null)
const problem = ref(null)
const mistakes = ref([])
const answer = ref('')
const showHow = ref(false)
const error = ref('')

const grades = computed(() => {
  const byGrade = {}
  for (const s of skills.value) (byGrade[s.grade] ??= []).push(s)
  return Object.entries(byGrade)
})
const visual = computed(() => visualFor(problem.value))
// The skill before this one, for a class that isn't ready yet.
const stepBack = computed(() => skills.value.find((s) => skill.value?.requires.includes(s.id)))

async function load() {
  error.value = ''
  try {
    skills.value = (await api.skills()).filter((s) => s.has_problems)
  } catch (e) {
    error.value = e.message
  }
}

async function choose(chosen) {
  skill.value = chosen
  mistakes.value = []
  await nextProblem()
  try {
    mistakes.value = await api.mistakes(chosen.id)
  } catch {
    // The problems still work without the list of mistakes.
  }
}

async function nextProblem(event) {
  error.value = ''
  answer.value = ''
  showHow.value = false
  try {
    problem.value = await api.newProblem(skill.value.id)
  } catch (e) {
    error.value = e.message
  }
  if (event) releaseFocusAfterPointer(event)
}

async function reveal() {
  error.value = ''
  try {
    answer.value = (await api.solution(problem.value.id)).answer
  } catch (e) {
    error.value = e.message
  }
}

function changeSkill() {
  skill.value = null
  problem.value = null
}

onMounted(load)
</script>

<template>
  <section class="teach">
    <header class="top">
      <h1>{{ skill ? skill.name : 'Teach the class' }}</h1>
      <button v-if="skill" type="button" @click="changeSkill">Change skill</button>
      <button type="button" @click="emit('back')">← Back</button>
    </header>

    <p v-if="error" role="alert" class="error">
      {{ error }}
      <button v-if="!skills.length" type="button" @click="load">Try again</button>
    </p>

    <template v-if="!skill">
      <p class="hint">
        Show problems on this screen, a projector or a TV. The class answers on slates or aloud.
        Nothing about the children is saved.
      </p>
      <section v-for="[grade, list] in grades" :key="grade" class="grade">
        <h2>Grade {{ grade }}</h2>
        <ul class="skills">
          <li v-for="s in list" :key="s.id">
            <button type="button" @click="choose(s)">{{ s.name }}</button>
          </li>
        </ul>
      </section>
    </template>

    <template v-else-if="problem">
      <div class="page">
        <div class="question-row">
          <p class="question" :class="{ story: problem.story }">
            {{ questionText(problem) }}
          </p>
          <button
            v-if="speechAvailable"
            type="button"
            class="say"
            aria-label="Read the question aloud"
            @click="
              (speak(spokenQuestion(problem), { force: true }), releaseFocusAfterPointer($event))
            "
          >
            🔊
          </button>
        </div>
        <ProblemVisual v-if="visual" :key="problem.id" :visual="visual" :seed="problem.id" />
        <ol v-if="problem.choices.length" class="choices">
          <li v-for="c in problem.choices" :key="c">{{ c }}</li>
        </ol>
        <p class="answer" :class="{ empty: !answer }" aria-live="polite">
          <template v-if="answer">Answer: {{ answer }}</template>
          <template v-else>?</template>
        </p>
      </div>

      <div class="actions">
        <button v-if="!showHow" type="button" @click="showHow = true">💡 Show how</button>
        <button v-if="!answer" type="button" @click="reveal">Show the answer</button>
        <button type="button" class="primary" @click="nextProblem">Next problem →</button>
        <button v-if="stepBack" type="button" @click="choose(stepBack)">
          Go back a step: {{ stepBack.name }}
        </button>
      </div>

      <HintPanel v-if="showHow" :key="problem.id" :problem-id="problem.id" />

      <details v-if="mistakes.length" class="watch">
        <summary>Watch for these mistakes</summary>
        <ul>
          <li v-for="m in mistakes" :key="m.id">{{ m.teacher_note }}</li>
        </ul>
      </details>
    </template>
  </section>
</template>

<style scoped>
.teach {
  display: grid;
  gap: 1.2rem;
}

.top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.6rem;
}

.top h1 {
  margin: 0 auto 0 0;
  font-size: 1.4rem;
}

.hint {
  color: var(--muted);
  margin: 0;
}

.grade h2 {
  font-size: 1.1rem;
  margin: 0 0 0.5rem;
}

.skills {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  padding: 0;
  margin: 0;
  list-style: none;
}

.question-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0.6rem;
}

/* Big enough to read from the back of a classroom. */
.question {
  margin: 0;
  text-align: center;
  font-size: clamp(2.4rem, 7vw, 5rem);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.question.story {
  max-inline-size: 32ch;
  font-size: clamp(1.4rem, 3.2vw, 2.2rem);
  line-height: 1.4;
}

.choices {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.4rem 1.6rem;
  margin: 0;
  font-size: clamp(1.3rem, 3vw, 2rem);
}

.answer {
  margin: 0;
  text-align: center;
  font-size: clamp(1.8rem, 5vw, 3.4rem);
  font-weight: 600;
  color: var(--good);
}

.answer.empty {
  color: var(--rule);
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
}

.watch summary {
  cursor: pointer;
  font-weight: 600;
}

.error {
  color: var(--try);
  font-weight: 600;
}
</style>
