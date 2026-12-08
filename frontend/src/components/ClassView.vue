<script setup>
// Class progress, for teachers and parents: suggested groups (learners working on
// the same skill), each learner's progress across every skill, and the mistakes
// each learner keeps making.
import { computed, onMounted, ref } from 'vue'
import { AVATARS, api } from '../lib/api.js'
import { classCsv, csvFilename, saveCsv } from '../lib/classCsv.js'
import { lastPractised } from '../lib/dates.js'
import { t } from '../lib/i18n.js'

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
const STATUS = Object.fromEntries(
  ['mastered', 'practising', 'not-started'].map((s) => [s, { label: t(`classView.status.${s}`) }]),
)

// Mastered without regular practice: confirmed by a check instead. Worth a look.
const CHECKED = {
  placement: t('classView.checks.placement'),
  'quick-check': t('classView.checks.quick-check'),
}

function checkedSummary(learner) {
  const counts = Object.values(learner.checked ?? {}).reduce(
    (n, by) => ({ ...n, [by]: (n[by] ?? 0) + 1 }),
    {},
  )
  const parts = Object.entries(CHECKED)
    .filter(([by]) => counts[by])
    .map(([by, check]) => t('classView.checkedBy', { count: counts[by], check }))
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
      <h1>
        {{ schoolClass ? t('classView.titleFor', { name: schoolClass.name }) : t('classView.title') }}
      </h1>
      <button type="button" @click="emit('back')">{{ t('app.back') }}</button>
    </header>

    <p v-if="error" role="alert" class="error">
      {{ error }}
      <button type="button" @click="load">{{ t('app.tryAgain') }}</button>
    </p>

    <template v-if="overview">
      <p v-if="!overview.learners.length">{{ t('classView.empty') }}</p>

      <template v-else>
        <h2>{{ t('classView.together') }}</h2>
        <p class="hint">{{ t('classView.togetherHint') }}</p>
        <ul class="groups">
          <li v-for="group in overview.groups" :key="group.skill_id ?? 'done'" class="group">
            <h3>
              {{ group.name }}
              <span v-if="group.grade" class="grade">{{ t('app.grade', { grade: group.grade }) }}</span>
            </h3>
            <ul class="names">
              <li v-for="id in group.learner_ids" :key="id">
                <span aria-hidden="true">{{ AVATARS[learnersById[id].avatar] ?? '🙂' }}</span>
                {{ learnersById[id].nickname }}
              </li>
            </ul>
            <p v-if="group.skill_id" class="group-actions">
              <button type="button" @click="emit('teach', { skillId: group.skill_id })">
                {{ t('classView.teachGroup') }}
              </button>
              <button
                type="button"
                @click="emit('teach', { skillId: group.skill_id, worksheet: true })"
              >
                {{ t('app.worksheet') }}
              </button>
            </p>
          </li>
        </ul>

        <template v-if="overview.mistake_groups?.length">
          <h2>{{ t('classView.sameMistake') }}</h2>
          <p class="hint">{{ t('classView.sameMistakeHint') }}</p>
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
                  {{ t('classView.teachWith', { skill: skillNames[group.skill_id] ?? t('classView.thisSkill') }) }}
                </button>
                <button
                  type="button"
                  @click="emit('teach', { skillId: group.skill_id, worksheet: true })"
                >
                  {{ t('app.worksheet') }}
                </button>
              </p>
            </li>
          </ul>
        </template>

        <section class="export">
          <button type="button" @click="download">{{ t('classView.download') }}</button>
          <p class="hint">
            {{ t('classView.downloadHint') }}
          </p>
        </section>

        <h2>{{ t('classView.each') }}</h2>
        <p class="legend" aria-hidden="true">
          <span v-for="(s, key) in STATUS" :key="key">
            <span :class="['mark', key]"></span> {{ s.label }}
          </span>
          <span><span class="mark mastered checked"></span> {{ t('classView.byCheck') }}</span>
        </p>
        <ul class="learners">
          <li v-for="learner in overview.learners" :key="learner.id" class="learner">
            <h3>
              <span aria-hidden="true">{{ AVATARS[learner.avatar] ?? '🙂' }}</span>
              {{ learner.nickname }}
            </h3>
            <p class="summary">
              {{
                t('classView.mastered', {
                  count: learner.mastered,
                  total: overview.skills.length,
                  checked: checkedSummary(learner) && ` ${checkedSummary(learner)}`,
                })
              }}
              <template v-if="learner.working_on">
                {{ t('classView.workingOn') }} <strong>{{ skillNames[learner.working_on] }}</strong>.
              </template>
              {{ lastPractised(learner.last_practised) }}
            </p>
            <!-- At a glance; the list below names each skill. -->
            <p class="dots" aria-hidden="true">
              <span
                v-for="skill in overview.skills"
                :key="skill.id"
                :class="['mark', learner.statuses[skill.id], { checked: learner.checked?.[skill.id] }]"
                :title="t('classView.skillStatus', { skill: skill.name, status: STATUS[learner.statuses[skill.id]].label })"
              ></span>
            </p>
            <div v-if="learner.mistakes.length" class="mistakes">
              <h4>{{ t('classView.keepsMaking') }}</h4>
              <ul>
                <li v-for="m in learner.mistakes" :key="m.id">
                  {{ m.note }}
                  <span class="count">{{ t('classView.recently', { count: m.problems }) }}</span>
                </li>
              </ul>
            </div>
            <details class="skills">
              <summary>
                {{ t('classView.seeEach')
                }}<span class="visually-hidden">{{ t('classView.forLearner', { name: learner.nickname }) }}</span>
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
                      {{ t('classView.byThe', { check: CHECKED[learner.checked[skill.id]] }) }}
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
