<script setup>
// Class progress, for teachers and parents: suggested groups (learners working on
// the same skill), each learner's progress across every skill, and the mistakes
// each learner keeps making.
import { computed, onMounted, ref } from 'vue'
import { AVATARS, api } from '../lib/api.js'
import { classCsv, csvFilename, saveCsv } from '../lib/classCsv.js'
import { lastPractised } from '../lib/dates.js'

// teach: { skillId, worksheet } opens Teach the class on a group's skill.
const emit = defineEmits(['back', 'teach'])
// The class to show, when the hub has several; null shows every learner.
const props = defineProps({ schoolClass: { type: Object, default: null } })

const overview = ref(null)
const error = ref('')

const skillNames = computed(() =>
  Object.fromEntries((overview.value?.skills ?? []).map((s) => [s.id, s.name])),
)
const learnersById = computed(() =>
  Object.fromEntries((overview.value?.learners ?? []).map((l) => [l.id, l])),
)

// Filled, half-filled and empty circles (drawn in CSS), so status doesn't rely on colour.
const STATUS = {
  mastered: { label: 'mastered' },
  practising: { label: 'practising' },
  'not-started': { label: 'not started' },
}

// Mastered without regular practice: confirmed by a check instead. Worth a look.
const CHECKED = { placement: 'placement check', 'quick-check': 'quick check' }

function checkedSummary(learner) {
  const counts = Object.values(learner.checked ?? {}).reduce(
    (n, by) => ({ ...n, [by]: (n[by] ?? 0) + 1 }),
    {},
  )
  const parts = Object.entries(CHECKED)
    .filter(([by]) => counts[by])
    .map(([by, words]) => `${counts[by]} by the ${words}`)
  return parts.length ? `(${parts.join(', ')})` : ''
}

async function load() {
  error.value = ''
  try {
    overview.value = await api.overview(props.schoolClass?.id ?? null)
  } catch (e) {
    error.value = e.message
  }
}

const download = () => saveCsv(classCsv(overview.value), csvFilename())

onMounted(load)
</script>

<template>
  <section class="class-view">
    <header class="top">
      <h1>Class progress<template v-if="schoolClass">: {{ schoolClass.name }}</template></h1>
      <button type="button" @click="emit('back')">← Back</button>
    </header>

    <p v-if="error" role="alert" class="error">
      {{ error }}
      <button type="button" @click="load">Try again</button>
    </p>

    <template v-if="overview">
      <p v-if="!overview.learners.length">No learners yet</p>

      <template v-else>
        <h2>Teach together</h2>
        <p class="hint">Learners working on the same skill, in teaching order.</p>
        <ul class="groups">
          <li v-for="group in overview.groups" :key="group.skill_id ?? 'done'" class="group">
            <h3>
              {{ group.name }}
              <span v-if="group.grade" class="grade">Grade {{ group.grade }}</span>
            </h3>
            <ul class="names">
              <li v-for="id in group.learner_ids" :key="id">
                <span aria-hidden="true">{{ AVATARS[learnersById[id].avatar] ?? '🙂' }}</span>
                {{ learnersById[id].nickname }}
              </li>
            </ul>
            <p v-if="group.skill_id" class="group-actions">
              <button type="button" @click="emit('teach', { skillId: group.skill_id })">
                🧑‍🏫 Teach this group
              </button>
              <button
                type="button"
                @click="emit('teach', { skillId: group.skill_id, worksheet: true })"
              >
                🖨️ Worksheet
              </button>
            </p>
          </li>
        </ul>

        <template v-if="overview.mistake_groups?.length">
          <h2>Same mistake</h2>
          <p class="hint">Learners who keep making the same mistake, with what helps.</p>
          <ul class="groups">
            <li v-for="group in overview.mistake_groups" :key="group.id" class="group">
              <p class="note">{{ group.note }}</p>
              <ul class="names">
                <li v-for="id in group.learner_ids" :key="id">
                  <span aria-hidden="true">{{ AVATARS[learnersById[id].avatar] ?? '🙂' }}</span>
                  {{ learnersById[id].nickname }}
                </li>
              </ul>
              <p class="group-actions">
                <button type="button" @click="emit('teach', { skillId: group.skill_id })">
                  🧑‍🏫 Teach with {{ skillNames[group.skill_id] ?? 'this skill' }}
                </button>
                <button
                  type="button"
                  @click="emit('teach', { skillId: group.skill_id, worksheet: true })"
                >
                  🖨️ Worksheet
                </button>
              </p>
            </li>
          </ul>
        </template>

        <section class="export">
          <button type="button" @click="download">⬇️ Download as a spreadsheet (CSV)</button>
          <p class="hint">
            Saved on this computer, for Excel, LibreOffice or Google Sheets. It has the learners'
            nicknames, so keep it with your class records and don't share it publicly.
          </p>
        </section>

        <h2>Each learner</h2>
        <p class="legend" aria-hidden="true">
          <span v-for="(s, key) in STATUS" :key="key">
            <span :class="['mark', key]"></span> {{ s.label }}
          </span>
          <span><span class="mark mastered checked"></span> mastered by a check</span>
        </p>
        <ul class="learners">
          <li v-for="learner in overview.learners" :key="learner.id" class="learner">
            <h3>
              <span aria-hidden="true">{{ AVATARS[learner.avatar] ?? '🙂' }}</span>
              {{ learner.nickname }}
            </h3>
            <p class="summary">
              Mastered {{ learner.mastered }} of {{ overview.skills.length }} skills{{
                checkedSummary(learner) ? ` ${checkedSummary(learner)}` : ''
              }}.
              <template v-if="learner.working_on">
                Working on <strong>{{ skillNames[learner.working_on] }}</strong>.
              </template>
              {{ lastPractised(learner.last_practised) }}
            </p>
            <!-- At a glance; the list below names each skill. -->
            <p class="dots" aria-hidden="true">
              <span
                v-for="skill in overview.skills"
                :key="skill.id"
                :class="['mark', learner.statuses[skill.id], { checked: learner.checked?.[skill.id] }]"
                :title="`${skill.name}: ${STATUS[learner.statuses[skill.id]].label}`"
              ></span>
            </p>
            <div v-if="learner.mistakes.length" class="mistakes">
              <h4>Keeps making these mistakes</h4>
              <ul>
                <li v-for="m in learner.mistakes" :key="m.id">
                  {{ m.note }}
                  <span class="count">({{ m.problems }} problems recently)</span>
                </li>
              </ul>
            </div>
            <details class="skills">
              <summary>
                See each skill<span class="visually-hidden"> for {{ learner.nickname }}</span>
              </summary>
              <ol>
                <li v-for="skill in overview.skills" :key="skill.id">
                  <span
                    :class="['mark', learner.statuses[skill.id], { checked: learner.checked?.[skill.id] }]"
                    aria-hidden="true"
                  ></span>
                  {{ skill.name }}:
                  <span class="status">
                    {{ STATUS[learner.statuses[skill.id]].label }}
                    <template v-if="learner.checked?.[skill.id]">
                      (by the {{ CHECKED[learner.checked[skill.id]] }})
                    </template>
                  </span>
                </li>
              </ol>
            </details>
          </li>
        </ul>
      </template>
    </template>
  </section>
</template>

<style scoped>
.class-view {
  display: grid;
  gap: 0.8rem;
}

.top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 0.6rem;
}

.top h1 {
  margin: 0;
}

/* More room above a section than inside it. */
h2 {
  margin: 1.2rem 0 0;
}

h3 {
  margin: 0;
  font-size: 1.1rem;
}

.hint,
.legend {
  margin: 0;
  color: var(--muted);
}

.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
}

.groups,
.learners,
.names,
.skills ol {
  list-style: none;
  margin: 0;
  padding: 0;
}

.groups,
.learners {
  display: grid;
  gap: 0.6rem;
}

.note {
  margin: 0;
}

.export {
  display: grid;
  justify-items: start;
  gap: 0.4rem;
  margin-block-start: 1.2rem;
}

.export .hint {
  margin: 0;
}

.group-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin: 0;
}

.group,
.learner {
  display: grid;
  gap: 0.4rem;
  padding: 0.8rem 1rem;
  border: 1px solid var(--border);
  border-radius: 16px;
  background: var(--surface);
}

.grade {
  margin-inline-start: 0.4rem;
  font-size: 0.85rem;
  font-weight: 500;
  color: var(--muted);
}

.names {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem 1rem;
}

.summary {
  margin: 0;
}

.dots {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  margin: 0;
}

.mark {
  display: inline-block;
  inline-size: 0.85rem;
  block-size: 0.85rem;
  border: 2px solid currentColor;
  border-radius: 50%;
  vertical-align: -0.1em;
}

.mark.mastered {
  color: var(--good);
  background: currentColor;
}

/* Mastered by a check, not practice: a ring with a hollow centre. */
.mark.mastered.checked {
  background: radial-gradient(circle, transparent 35%, currentColor 36%);
}

.mark.practising {
  color: var(--try);
  background: linear-gradient(90deg, currentColor 50%, transparent 50%);
}

.mark.not-started {
  color: var(--muted);
}

.skills summary {
  cursor: pointer;
  color: var(--muted);
}

.skills ol {
  margin-block-start: 0.4rem;
  display: grid;
  gap: 0.2rem;
}

.status,
.count {
  color: var(--muted);
}

.mistakes h4 {
  margin: 0;
  font-size: 1rem;
}

.mistakes ul {
  /* Solid bullets: a hollow circle would look like the "not started" mark. */
  list-style: disc;
  margin: 0.2rem 0 0;
  padding-inline-start: 1.2rem;
  display: grid;
  gap: 0.2rem;
}
</style>
