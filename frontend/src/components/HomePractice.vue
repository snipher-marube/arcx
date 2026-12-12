<script setup>
// Practising at home with no hub: the batch taken home (lib/homePractice.js). Answers
// are checked here, hints come from the batch, and every answer waits in the outbox
// until the phone is back on school Wi-Fi.
import { computed, onBeforeUnmount, ref } from 'vue'
import { AVATARS, sendOutbox } from '../lib/api.js'
import { questionText, spokenQuestion, visualFor } from '../lib/counting.js'
import { homePractice } from '../lib/homePractice.js'
import { t } from '../lib/i18n.js'
import { speak, stop } from '../lib/speech.js'
import ChoicePad from './ChoicePad.vue'
import HintPanel from './HintPanel.vue'
import NumberPad from './NumberPad.vue'
import ProblemVisual from './ProblemVisual.vue'

const emit = defineEmits(['done'])

const kept = ref(homePractice.get())
const left = computed(() => kept.value?.problems.filter((p) => !kept.value.done.includes(p.id)) ?? [])
const problem = computed(() => left.value[0] ?? null)
const answer = ref('')
const tried = ref([])
const result = ref(null) // 'right' | 'try'
const hints = ref(false)

const question = computed(() => questionText(problem.value))
const choices = computed(() => problem.value?.choices ?? [])
const visual = computed(() => visualFor(problem.value))

function check(given = Number(answer.value)) {
  homePractice.answer(problem.value, given)
  sendOutbox() // straight away when the hub is in reach; else on school Wi-Fi
  if (given === problem.value.answer) {
    result.value = 'right'
    speak(t('home.right'))
  } else {
    result.value = 'try'
    if (choices.value.length) tried.value = [...tried.value, given]
    answer.value = ''
    speak(t('home.tryAgain'))
  }
}

function next() {
  homePractice.solved(problem.value.id)
  kept.value = homePractice.get()
  answer.value = ''
  tried.value = []
  result.value = null
  hints.value = false
  if (problem.value) speak(spokenQuestion(problem.value))
}

function finish() {
  homePractice.clear()
  emit('done')
}

onBeforeUnmount(stop)
</script>

<template>
  <section class="home-practice">
    <header class="top">
      <span v-if="kept" class="who">
        <span aria-hidden="true">{{ AVATARS[kept.learner.avatar] ?? '🙂' }}</span>
        {{ kept.learner.nickname }}
      </span>
      <span class="skill">{{ t('home.title') }}<template v-if="kept?.name">: {{ kept.name }}</template></span>
      <button type="button" class="quiet" @click="emit('done')">{{ t('app.changeLearner') }}</button>
    </header>

    <div v-if="!problem" class="done pop">
      <p class="big" aria-hidden="true">🎉</p>
      <h1>{{ t('home.allDone') }}</h1>
      <p>{{ t('home.sendLater') }}</p>
      <button type="button" class="primary" @click="finish">{{ t('home.finish') }}</button>
    </div>

    <template v-else>
      <p class="left" role="status">{{ t('home.left', { count: left.length }) }}</p>
      <h1 class="question">{{ question }}</h1>
      <ProblemVisual v-if="visual" :key="problem.id" :visual="visual" :seed="problem.id" />
      <p class="feedback" :class="result" aria-live="polite">
        {{ result === 'right' ? t('home.right') : result === 'try' ? t('home.tryAgain') : '' }}
      </p>

      <button v-if="result === 'right'" type="button" class="primary" @click="next">
        {{ t('lesson.next') }}
      </button>
      <template v-else>
        <output v-if="!choices.length" class="answer" :aria-label="t('app.yourAnswer')">{{ answer || '?' }}</output>
        <ChoicePad v-if="choices.length" :choices="choices" :tried="tried" @choose="check" />
        <NumberPad v-else v-model="answer" @submit="check()" />
        <button v-if="!hints" type="button" class="hint-button" @click="hints = true">
          {{ t('lesson.hint') }}
        </button>
        <HintPanel v-else :problem-id="problem.id" start="nudge" :given="problem.hints" />
      </template>
    </template>
  </section>
</template>

<style scoped>
.home-practice {
  display: grid;
  gap: 16px;
  justify-items: center;
  text-align: center;
}

.top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  inline-size: 100%;
}

.who,
.skill {
  font-weight: 600;
}

.left {
  margin: 0;
  color: var(--muted);
}

.question {
  margin: 0;
  font-size: 2rem;
}

.answer {
  min-inline-size: 6rem;
  padding: 8px 16px;
  border: 2px solid var(--border);
  border-radius: 12px;
  font-size: 2rem;
  font-weight: 700;
}

.feedback {
  min-block-size: 1.5em;
  margin: 0;
  font-weight: 600;
}

.feedback.right {
  color: var(--good);
}

.feedback.try {
  color: var(--try);
}

.done .big {
  margin: 0;
  font-size: 3rem;
}
</style>
