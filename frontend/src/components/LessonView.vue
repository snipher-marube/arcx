<script setup>
// One problem at a time: answer with the number pad, get kind feedback,
// ask for hints, and move on. The answer is checked by the backend.
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { AVATARS, api } from '../lib/api.js'
import { homePractice } from '../lib/homePractice.js'
import { questionText, spokenQuestion, visualFor } from '../lib/counting.js'
import { releaseFocusAfterPointer } from '../lib/focus.js'
import { readAloud, setReadAloud, speak, speechAvailable, stop, toSpeech } from '../lib/speech.js'
import { t } from '../lib/i18n.js'
import ChoicePad from './ChoicePad.vue'
import HintPanel from './HintPanel.vue'
import NumberPad from './NumberPad.vue'
import ProblemVisual from './ProblemVisual.vue'
import AskView from './AskView.vue'
import SkillPath from './SkillPath.vue'
import Icon from './Icon.vue'

const props = defineProps({
  learner: { type: Object, required: true },
})
const emit = defineEmits(['change-learner'])

const skill = ref(null) // { skill_id, name, grade, status, review, reason }
const learningSkill = ref(null) // the skill being learned, not counting reviews
const problem = ref(null) // { id, kind, question, operands, story, can_explain }
const answer = ref('')
const tried = ref([]) // choices tapped and wrong, for choice problems
const result = ref(null) // last answer result from the backend
const feedback = ref('') // what the live region announces
const hintStart = ref(null) // set when hints are open
const explanation = ref('') // "Explain it another way", once it has arrived
const explaining = ref(false) // waiting for the explanation
const explainTried = ref(false) // one explanation per problem
const explanationBox = ref(null)
const newSkill = ref('')
const allDone = ref(false)
const error = ref('')
const busy = ref(false)
const celebration = ref('') // the name of a skill just learned, while its moment shows
let celebrated = null // the skill already celebrated, so it's only celebrated once
const showPath = ref(false) // "My path" is open; the lesson waits underneath
const showAsk = ref(false) // "Ask a question" is open; the lesson waits underneath

const solved = computed(() => result.value?.correct === true)
// The hub couldn't be reached: the answer waits in the outbox (lib/outbox.js).
const saved = computed(() => result.value?.queued === true)
// Offered once the child has tried and got it wrong, for adding and take-away sums.
const canExplain = computed(
  () => problem.value?.can_explain && result.value && !result.value.correct && !explainTried.value,
)

// Counting and coin problems need their picture on screen to be answered.
const question = computed(() => questionText(problem.value))
const spoken = computed(() => spokenQuestion(problem.value))
const choices = computed(() => problem.value?.choices ?? [])
// What the answer box shows: the number typed, or the word chosen once it's right.
const shownAnswer = computed(() =>
  choices.value.length ? (solved.value ? choices.value[Number(answer.value)] : '') : answer.value,
)

const problemVisual = computed(() => visualFor(problem.value))

async function nextProblem() {
  busy.value = true
  error.value = ''
  try {
    const next = await api.nextSkill(props.learner.public_id)
    if (!next.skill_id) {
      allDone.value = true
      feedback.value = next.reason
      return
    }
    // A review is a quick visit to an old skill; coming back from it isn't a new skill.
    const previous = learningSkill.value
    if (previous && next.skill_id !== previous && previous !== celebrated) {
      const learned = await justLearned(previous)
      if (learned) {
        celebrated = previous
        celebration.value = learned
        feedback.value = t('lesson.learned', { skill: learned })
        speak(t('lesson.wellDone', { text: feedback.value }))
        return
      }
    }
    celebration.value = ''
    newSkill.value = !next.review && previous && previous !== next.skill_id ? next.name : ''
    if (!next.review) learningSkill.value = next.skill_id
    skill.value = next
    problem.value = await api.newProblem(next.skill_id, props.learner.public_id)
    answer.value = ''
    tried.value = []
    result.value = null
    hintStart.value = null
    explanation.value = ''
    explainTried.value = false
    const badge = next.review ? t('lesson.reviewBadge') : newSkill.value ? t('lesson.newSkill') : ''
    feedback.value = badge ? `${badge} ${next.name}` : ''
    speak(badge ? `${badge} ${spoken.value}` : spoken.value)
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

// The skill's name if it is mastered now. The lesson moves on to another skill when
// one is mastered, but also for a quick review, so ask rather than guess.
async function justLearned(skillId) {
  try {
    const skill = (await api.path(props.learner.public_id)).skills.find((s) => s.id === skillId)
    return skill?.status === 'mastered' ? skill.name : ''
  } catch {
    return '' // no celebration is better than a stuck lesson
  }
}

async function check() {
  busy.value = true
  error.value = ''
  try {
    const given = Number(answer.value)
    result.value = await api.answer(problem.value.id, given)
    if (saved.value) result.value.feedback = t('lesson.saved')
    feedback.value = result.value.feedback
    speak(result.value.feedback)
    if (!result.value.correct && !saved.value) {
      if (choices.value.length) tried.value = [...tried.value, given]
      answer.value = ''
    }
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

function showHints() {
  hintStart.value = result.value?.next_hint ?? 'nudge'
}

// The AI explains the method in simpler words, while the child waits. If it can't
// (slow, not running, or its words failed the checks), show the normal hints.
async function explainAnotherWay() {
  explainTried.value = true
  explaining.value = true
  feedback.value = t('lesson.explainingLong')
  try {
    const { text } = await api.explain(problem.value.id)
    if (text) {
      explanation.value = text
      feedback.value = text
      speak(text)
      // On a phone it lands below the number pad: bring it into view.
      await nextTick()
      explanationBox.value?.scrollIntoView?.({ block: 'nearest' })
      return
    }
  } catch {
    // Fall through to the hints.
  } finally {
    explaining.value = false
  }
  feedback.value = t('lesson.useHints')
  speak(feedback.value)
  showHints()
}

function sayQuestion() {
  speak(spoken.value, { force: true })
}

// A batch to practise at home with no hub (HomePractice.vue).
const homeNote = ref('')
async function takeHome() {
  homeNote.value = t('home.taking')
  try {
    const batch = await api.homeBatch(props.learner.public_id)
    homePractice.save(props.learner, batch)
    homeNote.value = t('home.taken', { count: batch.problems.length })
  } catch (e) {
    homeNote.value = e.message
  }
}

function choose(i) {
  answer.value = String(i)
  check()
}

onMounted(nextProblem)
onBeforeUnmount(stop)
</script>

<template>
  <SkillPath v-if="showPath" :learner="learner" @back="showPath = false" />
  <AskView v-else-if="showAsk" @back="showAsk = false" />
  <section v-show="!showPath && !showAsk" class="lesson">
    <header class="top">
      <span class="who">
        <span aria-hidden="true">{{ AVATARS[learner.avatar] ?? '🙂' }}</span>
        {{ learner.nickname }}
      </span>
      <span class="controls">
        <button
          v-if="speechAvailable"
          type="button"
          class="quiet"
          :aria-pressed="readAloud ? 'true' : 'false'"
          @click="setReadAloud(!readAloud), releaseFocusAfterPointer($event)"
        >
          <Icon :name="readAloud ? 'volume-on' : 'volume-off'" /> {{ t('app.readAloud') }}
        </button>
        <button type="button" class="quiet" @click="stop(); showPath = true">
          <Icon name="map" /> {{ t('lesson.myPath') }}
        </button>
        <button type="button" class="quiet" @click="stop(); showAsk = true">
          <Icon name="help" /> {{ t('lesson.ask') }}
        </button>
        <button type="button" class="quiet" @click="takeHome">
          <Icon name="download" /> {{ t('home.take') }}
        </button>
        <button type="button" class="quiet" @click="emit('change-learner')">{{ t('app.changeLearner') }}</button>
      </span>
    </header>
    <p v-if="homeNote" class="home-note" role="status">{{ homeNote }}</p>

    <!-- One polite live region for feedback, so screen readers announce it. -->
    <p class="visually-hidden" aria-live="polite">{{ feedback }}</p>

    <p v-if="error" role="alert" class="error">
      {{ error }}
      <button type="button" @click="nextProblem">{{ t('app.tryAgain') }}</button>
    </p>

    <div v-if="allDone" class="done pop">
      <p class="big">🎉</p>
      <h1>{{ feedback }}</h1>
    </div>

    <div v-else-if="celebration" class="done celebrate">
      <p class="big star" aria-hidden="true">⭐</p>
      <h1>{{ t('lesson.learned', { skill: celebration }) }}</h1>
      <p>{{ t('lesson.newStar') }}</p>
      <div class="actions">
        <button type="button" class="primary" :disabled="busy" @click="nextProblem">
          {{ t('lesson.keepGoing') }}
        </button>
        <button type="button" @click="showPath = true">{{ t('lesson.seePath') }}</button>
      </div>
    </div>

    <template v-else-if="problem">
      <div class="work">
        <div class="side">
          <p class="skill">
            <span v-if="skill.review" class="review-badge pop">{{ t('lesson.review') }}</span>
            <span v-else-if="newSkill" class="new-skill pop">{{ t('lesson.newSkill') }}</span>
            {{ skill.name }}
          </p>

          <div class="page">
            <div class="question-row">
              <h1
                class="question"
                :class="{ story: problem.story }"
                :aria-label="t('app.question', { question: toSpeech(question) })"
              >
                {{ question }}
              </h1>
              <button
                v-if="speechAvailable"
                type="button"
                class="say"
                :aria-label="t('app.readQuestion')"
                @click="sayQuestion(), releaseFocusAfterPointer($event)"
              >
                <Icon name="volume-on" :size="28" />
              </button>
            </div>

            <ProblemVisual
              v-if="problemVisual"
              :key="problem.id"
              :visual="problemVisual"
              :seed="problem.id"
            />

            <!-- Always there, so the words appearing never push anything down. -->
            <p
              class="feedback"
              :class="result ? ['pop', result.correct ? 'good' : saved ? '' : 'try'] : []"
              aria-hidden="true"
            >
              {{ result?.feedback }}
            </p>
          </div>

          <div v-if="explanation && !solved && !saved" ref="explanationBox" class="explanation later pop">
            <!-- Announced through the live region; hidden here so it isn't read twice. -->
            <p aria-hidden="true">{{ explanation }}</p>
            <button
              v-if="speechAvailable"
              type="button"
              class="say"
              :aria-label="t('lesson.readExplanation')"
              @click="speak(explanation, { force: true }), releaseFocusAfterPointer($event)"
            >
              <Icon name="volume-on" :size="28" />
            </button>
          </div>
          <HintPanel
            v-if="hintStart && !solved && !saved"
            class="later"
            :problem-id="problem.id"
            :start="hintStart"
          />
        </div>

        <!-- The answer box sits over the pad, like a calculator's display. -->
        <div class="side">
          <output
            v-if="!choices.length || solved"
            class="answer"
            :class="{ empty: !shownAnswer && !solved, solved }"
            :aria-label="t('app.yourAnswer')"
          >
            {{ shownAnswer || '?' }}<span v-if="solved" :aria-label="t('lesson.correct')"> ✓</span>
          </output>

          <button v-if="solved || saved" type="button" class="primary next" :disabled="busy" @click="nextProblem">
            {{ t('lesson.next') }}
          </button>

          <template v-else>
            <ChoicePad
              v-if="choices.length"
              :choices="choices"
              :tried="tried"
              :disabled="busy"
              @choose="choose"
            />
            <NumberPad v-else v-model="answer" :disabled="busy" @submit="check" />
            <div class="help-buttons">
              <button v-if="!hintStart" type="button" class="hint-button" @click="showHints">
                <Icon name="lightbulb" :size="22" />
                {{ t('lesson.hint') }}
              </button>
              <button
                v-if="canExplain || explaining"
                type="button"
                class="explain-button"
                :disabled="explaining"
                :aria-busy="explaining ? 'true' : 'false'"
                @click="explainAnotherWay"
              >
                <Icon name="message" :size="22" />
                {{ explaining ? t('lesson.explaining') : t('lesson.explain') }}
              </button>
            </div>
          </template>
        </div>
      </div>
    </template>
  </section>
</template>

<style scoped>
.lesson {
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

.controls {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.question-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 0.6rem;
}

.say {
  flex: none;
  font-size: 1.6rem;
  border-radius: 50%;
  padding: 0;
  inline-size: 3.4rem;
  block-size: 3.4rem;
}

.who {
  font-weight: 600;
  font-size: 1.1rem;
}

.who span {
  font-size: 1.6rem;
}

.skill {
  margin: 0;
  text-align: center;
  color: var(--muted);
  font-weight: 600;
}

.new-skill,
.review-badge {
  display: inline-block;
  margin-inline-end: 0.4rem;
  padding: 0.2rem 0.6rem;
  border-radius: 8px;
  font-size: 0.85rem;
}

.new-skill {
  background: var(--brand);
  color: var(--brand-text);
}

.review-badge {
  box-shadow: inset 0 0 0 2px var(--brand);
  color: var(--brand);
}

.help-buttons {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.6rem;
}

.explanation {
  display: flex;
  align-items: flex-start;
  gap: 0.6rem;
  padding: 0.8rem 1rem;
  border-radius: 16px;
  background: var(--brand-soft);
  font-size: 1.25rem;
  line-height: 1.45;
}

.explanation p {
  margin: 0;
  flex: 1;
}

.question {
  margin: 0;
  text-align: center;
  font-size: clamp(2.2rem, 9vw, 3.6rem);
  font-variant-numeric: tabular-nums;
}

/* A word problem is a few sentences, not a short sum: smaller, easy-to-read lines. */
.question.story {
  max-inline-size: 30ch;
  font-size: clamp(1.4rem, 5vw, 1.9rem);
  font-weight: 600;
  line-height: 1.4;
  text-wrap: pretty;
}

.answer {
  justify-self: center;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.2em;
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

/* The signature: an empty ruled box that fills in green with a tick when right. */
.answer.empty {
  color: var(--muted);
  border-style: dashed;
}

.answer.solved {
  border-color: var(--good);
  background: var(--good-soft);
  color: var(--good);
}

.feedback {
  margin: 0;
  min-block-size: 1.45em; /* one line kept free, so the words barely move the pad */
  text-align: center;
  text-wrap: balance;
  font-weight: 600;
  font-size: 1.15rem;
}

.feedback.good {
  color: var(--good);
}

.feedback.try {
  color: var(--try);
}

.next,
.hint-button,
.explain-button {
  justify-self: center;
  min-inline-size: 14rem;
}

.next {
  font-size: 1.3rem;
}

.done {
  text-align: center;
}

.big {
  font-size: 4rem;
  margin: 0;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.75rem;
}

@media (prefers-reduced-motion: no-preference) {
  .star {
    animation: star 700ms cubic-bezier(0.2, 0, 0, 1);
  }
  @keyframes star {
    from {
      transform: scale(0.3) rotate(-30deg);
      opacity: 0;
    }
    60% {
      transform: scale(1.2) rotate(8deg);
    }
  }
}

.home-note {
  margin: 0;
  color: var(--muted);
  text-align: center;
}

.error {
  color: var(--try);
  font-weight: 600;
}
/* Laptops: sized to the screen's height, so the page and the pad fit without scrolling. */
@media (min-width: 900px) and (orientation: landscape) {
  .question {
    font-size: clamp(2rem, 7vh, 3.4rem);
  }
  .page {
    gap: 12px;
    padding-block: 16px;
  }
}
</style>
