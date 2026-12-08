<script setup>
// Teach mode: the teacher shows one skill's problems to the whole class on one screen
// (a laptop, projector or TV). Children answer on slates or aloud. Problems have no
// learner, so nothing about any child is saved, and their answers can be shown.
import { computed, onMounted, ref } from 'vue'
import { api } from '../lib/api.js'
import { questionText, spokenQuestion, visualFor } from '../lib/counting.js'
import { releaseFocusAfterPointer } from '../lib/focus.js'
import { speak, speechAvailable } from '../lib/speech.js'
import { t } from '../lib/i18n.js'
import HintPanel from './HintPanel.vue'
import Icon from './Icon.vue'
import ProblemVisual from './ProblemVisual.vue'
import WorksheetView from './WorksheetView.vue'

// start: { skillId, worksheet } opens straight on a skill, from a group in the class view.
const props = defineProps({ start: { type: Object, default: null } })

const skills = ref([])
const skill = ref(null)
const problem = ref(null)
const mistakes = ref([])
const answer = ref('')
const showHow = ref(false)
// How many of the class got it: 'most', 'some' or 'few'. Only shapes the advice; never saved.
const got = ref(null)
const error = ref('')
const printing = ref(false)

const grades = computed(() => {
  const byGrade = {}
  for (const s of skills.value) (byGrade[s.grade] ??= []).push(s)
  return Object.entries(byGrade)
})
const visual = computed(() => visualFor(problem.value))
// The skill before this one, for a class that isn't ready yet.
const stepBack = computed(() => skills.value.find((s) => skill.value?.requires.includes(s.id)))
// The skill that builds on this one, for a class that is ready to move on.
const stepOn = computed(() => skills.value.find((s) => s.requires.includes(skill.value?.id)))

async function load() {
  error.value = ''
  try {
    skills.value = (await api.skills()).filter((s) => s.has_problems)
  } catch (e) {
    error.value = e.message
    return
  }
  // A skill with no problems yet isn't listed: then the teacher picks one.
  const first = props.start && skills.value.find((s) => s.id === props.start.skillId)
  if (first) {
    await choose(first)
    printing.value = Boolean(props.start.worksheet)
  }
}

async function choose(chosen) {
  printing.value = false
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
  got.value = null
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
  printing.value = false
  skill.value = null
  problem.value = null
}

onMounted(load)
</script>

<template>
  <section class="teach">
    <header class="page-head no-print">
      <div>
        <h1>{{ skill ? skill.name : t('teach.title') }}</h1>
        <p class="sub">{{ skill ? t('app.grade', { grade: skill.grade }) : t('teach.hint') }}</p>
      </div>
      <p v-if="skill" class="head-actions">
        <button v-if="!printing" type="button" @click="printing = true">
          <Icon name="printer" />
          {{ t('app.worksheet') }}
        </button>
        <button type="button" @click="changeSkill">{{ t('teach.changeSkill') }}</button>
      </p>
    </header>

    <p v-if="error" role="alert" class="error">
      {{ error }}
      <button v-if="!skills.length" type="button" @click="load">{{ t('app.tryAgain') }}</button>
    </p>

    <template v-if="!skill">
      <div class="grades">
      <section
        v-for="[grade, list] in grades"
        :key="grade"
        class="panel grade"
        :class="{ long: list.length > 10 }"
      >
        <h2>{{ t('app.grade', { grade }) }}</h2>
        <ul class="skills">
          <li v-for="s in list" :key="s.id">
            <button type="button" @click="choose(s)">{{ s.name }}</button>
          </li>
        </ul>
      </section>
      </div>
    </template>

    <WorksheetView v-else-if="printing" :skill="skill" @back="printing = false" />

    <template v-else-if="problem">
      <div class="work">
        <div class="side">
          <div class="page">
            <div class="question-row">
              <p class="question" :class="{ story: problem.story }">
                {{ questionText(problem) }}
              </p>
              <button
                v-if="speechAvailable"
                type="button"
                class="say"
                :aria-label="t('app.readQuestion')"
                @click="
                  (speak(spokenQuestion(problem), { force: true }), releaseFocusAfterPointer($event))
                "
              >
                <Icon name="volume-on" :size="28" />
              </button>
            </div>
            <ProblemVisual v-if="visual" :key="problem.id" :visual="visual" :seed="problem.id" />
            <ol v-if="problem.choices.length" class="choices">
              <li v-for="c in problem.choices" :key="c">{{ c }}</li>
            </ol>
            <p class="answer" :class="{ empty: !answer }" aria-live="polite">
              <template v-if="answer">{{ t('teach.answer', { answer }) }}</template>
              <template v-else>?</template>
            </p>
          </div>
          <HintPanel v-if="showHow" :key="problem.id" class="later" :problem-id="problem.id" />
        </div>
        <div class="side">
          <div class="actions">
            <button v-if="!showHow" type="button" @click="showHow = true">
              <Icon name="lightbulb" />
              {{ t('teach.showHow') }}
            </button>
            <button v-if="!answer" type="button" @click="reveal">{{ t('teach.showAnswer') }}</button>
            <button type="button" class="primary" @click="nextProblem">{{ t('lesson.next') }}</button>
            <button v-if="stepBack" type="button" @click="choose(stepBack)">
              {{ t('teach.stepBack', { skill: stepBack.name }) }}
            </button>
          </div>

          <section v-if="answer" class="panel check" :aria-label="t('teach.classCheck')">
            <p class="check-ask">{{ t('teach.howMany') }}</p>
            <div class="actions" role="group" :aria-label="t('teach.howMany')">
              <button
                v-for="value in ['most', 'some', 'few']"
                :key="value"
                type="button"
                :aria-pressed="got === value"
                @click="got = value"
              >
                {{ t(`teach.${value}`) }}
              </button>
            </div>
            <p v-if="got === 'most'" class="advice" aria-live="polite">
              {{ t('teach.adviceMost') }}
              <button v-if="stepOn" type="button" @click="choose(stepOn)">
                {{ t('teach.moveOn', { skill: stepOn.name }) }}
              </button>
            </p>
            <p v-else-if="got === 'some'" class="advice" aria-live="polite">
              {{ t('teach.adviceSome') }}
            </p>
            <p v-else-if="got === 'few'" class="advice" aria-live="polite">
              {{ stepBack ? t('teach.adviceBack') : t('teach.adviceObjects')
              }}{{ mistakes.length ? t('teach.adviceMistakes') : '' }}
            </p>
          </section>


          <details v-if="mistakes.length" class="panel watch later">
            <summary>{{ t('teach.watch') }}</summary>
            <ul>
              <li v-for="m in mistakes" :key="m.id">{{ m.teacher_note }}</li>
            </ul>
          </details>
        </div>
      </div>
    </template>
  </section>
</template>

<style scoped>
.teach {
  display: grid;
  gap: 24px;
}

.page-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-end;
  gap: 12px 24px;
}

h1,
h2 {
  margin: 0;
  font-weight: 500;
}

h1 {
  font-size: 28px;
  line-height: 1.15;
}

h2 {
  font-size: 17px;
}

.sub {
  max-inline-size: 64ch;
  margin: 4px 0 0;
  color: var(--muted);
  font-size: 14px;
}

.head-actions,
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 0;
}

.panel {
  padding: 20px;
  border: 1px solid var(--hairline);
  border-radius: 14px;
  background: var(--surface);
}

.grades {
  display: grid;
  gap: 16px;
}

.grade {
  display: grid;
  gap: 12px;
}

.skills {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding: 0;
  margin: 0;
  list-style: none;
}

/* The problem: the exercise book page, big enough to read from the back of a classroom. */
.question-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 12px;
}

.question {
  margin: 0;
  text-align: center;
  font-size: clamp(40px, 6vw, 88px);
  font-weight: 500;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.question.story {
  max-inline-size: 32ch;
  font-size: clamp(24px, 3vw, 40px);
  line-height: 1.4;
}

.frame .say {
  min-block-size: 56px;
  min-inline-size: 56px;
  padding: 0;
  border-radius: 50%;
  color: var(--text-2);
}

.choices {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px 32px;
  margin: 0;
  font-size: clamp(24px, 3vw, 36px);
}

.answer {
  margin: 0;
  text-align: center;
  font-size: clamp(32px, 4.5vw, 60px);
  font-weight: 500;
  color: var(--good);
}

.answer.empty {
  color: var(--rule);
}

.check {
  display: grid;
  gap: 12px;
}

.check-ask {
  margin: 0;
  font-weight: 500;
}

.frame .check [aria-pressed='true'] {
  border-color: var(--good);
  background: var(--good-soft);
  color: var(--text);
}

.advice {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 16px;
  margin: 0;
  color: var(--text-2);
}

.watch summary {
  cursor: pointer;
  font-weight: 500;
}

.watch ul {
  display: grid;
  gap: 4px;
  margin: 12px 0 0;
  padding-inline-start: 20px;
}

.error {
  margin: 0;
  color: var(--try);
}

@media print {
  .no-print {
    display: none;
  }
}
/* Laptops and projectors: the skill list's grades side by side, and the problem
   beside its controls, sized from the screen's height, so nothing needs scrolling. */
@media (min-width: 900px) and (orientation: landscape) {
  .grades {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr));
    gap: 12px;
    align-items: start;
  }
  .grade {
    gap: 8px;
    padding: 16px;
  }
  /* A grade with many skills gets two columns' room, so its names pair up. */
  .grade.long {
    grid-column: span 2;
  }
  .skills {
    gap: 6px;
  }
  .skills button {
    min-block-size: 32px;
    padding: 0 10px;
    font-size: 14px;
  }
  .question {
    font-size: clamp(40px, 9vh, 88px);
  }
  .answer {
    font-size: clamp(32px, 7vh, 60px);
  }
  .work {
    grid-template-columns: minmax(0, 1fr) 360px;
  }
  .work .actions > * {
    flex: 1 1 auto;
  }
}
</style>
