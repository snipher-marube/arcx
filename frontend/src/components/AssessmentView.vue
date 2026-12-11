<script setup>
// The term assessment (pre or post), started by a teacher for the class. The same
// fixed questions for everyone in a grade. The child is never told whether an answer
// was right: no hints, no marks, only "Thank you". Answers never count towards
// mastery. A child who stops carries on from the first unanswered question.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { AVATARS, api } from '../lib/api.js'
import { releaseFocusAfterPointer } from '../lib/focus.js'
import { speak, speechAvailable, stop, toSpeech } from '../lib/speech.js'
import { t } from '../lib/i18n.js'
import ChoicePad from './ChoicePad.vue'
import NumberPad from './NumberPad.vue'
import Icon from './Icon.vue'

const props = defineProps({
  learner: { type: Object, required: true },
  assessment: { type: Object, required: true }, // from GET /api/learners/{id}/assessment
})
const emit = defineEmits(['done', 'change-learner'])

const items = props.assessment.items
const stage = ref('intro') // 'intro' | 'questions' | 'done'
const index = ref(Math.max(0, items.findIndex((i) => !i.answered)))
const answer = ref('')
const thanks = ref('')
const error = ref('')
const busy = ref(false)

const item = computed(() => items[index.value])

// What the screen shows and what is read aloud, per subtask.
const question = computed(() => {
  const { subtask, values } = item.value
  if (subtask === 'number-identification') return t('assessment.identify')
  if (subtask === 'quantity-discrimination') return t('assessment.more')
  if (subtask === 'missing-number') return values.map((v) => v ?? '__').join(', ')
  return `${values[0]} ${subtask === 'addition' ? '+' : '-'} ${values[1]} = ?`
})
const spoken = computed(() => {
  const { subtask, values } = item.value
  if (subtask === 'number-identification') return t('assessment.identifySpoken', { n: values[0] })
  if (subtask === 'missing-number')
    return `${t('assessment.missing')} ${values.map((v) => v ?? t('speech.what')).join(', ')}`
  return toSpeech(question.value)
})
// With no voice on this device, the number to find is shown for a grown-up to read out.
const shownNumber = computed(() =>
  item.value.subtask === 'number-identification' && !speechAvailable.value ? item.value.values[0] : null,
)

function ask() {
  answer.value = ''
  speak(spoken.value)
}

function begin() {
  stage.value = 'questions'
  ask()
}

async function send(given) {
  busy.value = true
  error.value = ''
  try {
    const res = await api.answerAssessment(props.assessment.id, item.value.position, given)
    thanks.value = res.message
    const next = items.findIndex((i, n) => n > index.value && !i.answered)
    if (res.finished || next === -1) {
      stage.value = 'done'
      speak(`${res.message} ${t('assessment.allDone', { name: props.learner.nickname })}`)
    } else {
      index.value = next
      ask()
    }
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

onMounted(() => speak(`${t('placement.hi', { name: props.learner.nickname })} ${t('assessment.intro')}`))
onBeforeUnmount(stop)
</script>

<template>
  <section class="assessment">
    <header class="top">
      <span class="who">
        <span aria-hidden="true">{{ AVATARS[learner.avatar] ?? '🙂' }}</span>
        {{ learner.nickname }}
      </span>
      <button type="button" class="quiet" @click="emit('change-learner')">{{ t('app.changeLearner') }}</button>
    </header>

    <p class="visually-hidden" aria-live="polite">{{ thanks }}</p>
    <p v-if="error" role="alert" class="error">
      {{ error }}
      <button type="button" :disabled="busy" @click="send(Number(answer))">{{ t('app.tryAgain') }}</button>
    </p>

    <div v-if="stage === 'intro'" class="intro pop">
      <p class="big" aria-hidden="true">👋</p>
      <h1>{{ t('placement.hi', { name: learner.nickname }) }}</h1>
      <p class="lead">{{ t('assessment.intro') }}</p>
      <button type="button" class="primary wide" @click="begin">{{ t('placement.start') }}</button>
    </div>

    <template v-else-if="stage === 'questions'">
      <p class="count">{{ t('assessment.progress', { n: item.position, total: items.length }) }}</p>
      <p v-if="thanks" class="thanks" aria-hidden="true">{{ thanks }}</p>
      <div class="work">
        <div class="side">
          <div class="page">
            <div class="question-row">
              <h1 class="question" :aria-label="spoken">{{ question }}</h1>
              <button
                v-if="speechAvailable"
                type="button"
                class="say"
                :aria-label="t('app.readQuestion')"
                @click="speak(spoken, { force: true }), releaseFocusAfterPointer($event)"
              >
                <Icon name="volume-on" :size="28" />
              </button>
            </div>
            <p v-if="shownNumber !== null" class="shown">{{ shownNumber }}</p>
          </div>
        </div>
        <div class="side">
          <template v-if="item.choices.length">
            <ChoicePad
              :key="item.position"
              :choices="item.choices"
              :disabled="busy"
              @choose="(i) => send(item.choices[i])"
            />
          </template>
          <template v-else>
            <output class="answer" :class="{ empty: !answer }" :aria-label="t('app.yourAnswer')">
              {{ answer || '?' }}
            </output>
            <NumberPad v-model="answer" :disabled="busy" @submit="send(Number(answer))" />
          </template>
        </div>
      </div>
    </template>

    <div v-else class="done pop">
      <p class="big" aria-hidden="true">🌟</p>
      <h1>{{ t('assessment.allDone', { name: learner.nickname }) }}</h1>
      <button type="button" class="primary wide" @click="emit('done')">{{ t('placement.startLearning') }}</button>
    </div>
  </section>
</template>

<style scoped>
.assessment {
  display: grid;
  gap: 1rem;
}

.top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 0.6rem;
}

.who {
  font-weight: 600;
  font-size: 1.1rem;
}

.who span {
  font-size: 1.6rem;
}

.intro,
.done {
  display: grid;
  justify-items: center;
  gap: 0.8rem;
  text-align: center;
}

.intro h1,
.done h1,
.big,
.lead,
.count,
.thanks,
.question,
.shown {
  margin: 0;
}

.big {
  font-size: 4rem;
}

.lead {
  max-inline-size: 30rem;
  font-size: 1.2rem;
}

.wide {
  min-inline-size: 14rem;
  font-size: 1.3rem;
}

.count {
  text-align: center;
  color: var(--muted);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.thanks {
  text-align: center;
  font-weight: 600;
  color: var(--brand);
}

.question-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0.6rem;
}

.question,
.shown {
  text-align: center;
  font-size: clamp(2.2rem, 9vw, 3.6rem);
  font-variant-numeric: tabular-nums;
}

.say {
  flex: none;
  border-radius: 50%;
  padding: 0;
  inline-size: 3.4rem;
  block-size: 3.4rem;
}

.answer {
  justify-self: center;
  display: flex;
  align-items: center;
  justify-content: center;
  min-inline-size: 7rem;
  min-block-size: var(--answer-size, 4.4rem);
  padding: 0 1rem;
  border: 2px solid var(--rule);
  border-radius: 16px;
  background: var(--surface);
  font-size: 2.6rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.answer.empty {
  color: var(--muted);
  border-style: dashed;
}

.error {
  color: var(--try);
  font-weight: 600;
}
</style>
