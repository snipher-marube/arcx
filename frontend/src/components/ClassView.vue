<script setup>
// Class progress, for teachers and parents: a few figures, suggested groups
// (learners working on the same skill or making the same mistake), the mark book
// (every learner against every skill) and the mistakes each learner keeps making.
import { computed, onMounted, ref } from 'vue'
import { AVATARS, api } from '../lib/api.js'
import { classCsv, csvFilename, saveCsv } from '../lib/classCsv.js'
import { lastPractised } from '../lib/dates.js'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'

// teach: { skillId, worksheet } opens Teach the class on a group's skill.
const emit = defineEmits(['teach'])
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

// The mark book's top row: one heading per grade, over that grade's skills.
const grades = computed(() =>
  (overview.value?.skills ?? []).reduce((runs, skill) => {
    const last = runs.at(-1)
    if (last && last.grade === skill.grade) last.span++
    else runs.push({ grade: skill.grade, span: 1 })
    return runs
  }, []),
)

const stats = computed(() => {
  const learners = overview.value?.learners ?? []
  const mastered = learners.reduce((n, l) => n + l.mastered, 0)
  return [
    {
      key: 'learners',
      value: learners.length,
      note: t('classView.stats.practisedToday', {
        count: learners.filter((l) => l.last_practised && lastPractised(l.last_practised) === t('dates.today')).length,
      }),
    },
    {
      key: 'mastered',
      value: mastered,
      note: t('classView.stats.perLearner', {
        average: learners.length ? Math.round((mastered / learners.length) * 10) / 10 : 0,
      }),
    },
    {
      key: 'groups',
      value: (overview.value?.groups ?? []).filter((g) => g.skill_id).length,
      note: t('classView.stats.groupsNote'),
    },
    {
      key: 'mistakes',
      value: learners.filter((l) => l.mistakes.length).length,
      note: t('classView.stats.mistakesNote'),
    },
  ]
})

function markLabel(learner, skill) {
  const by = learner.checked?.[skill.id]
  const status = STATUS[learner.statuses[skill.id]].label
  return by ? `${status} ${t('classView.byThe', { check: CHECKED[by] })}` : status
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

// End of the school year: the hub deletes the class's learners on 1 January (the
// backend's services/retention.py). Warn from 1 October, and let the teacher keep it.
const WARN_DAYS = 92
const kept = ref(null) // the class after "Keep", since the prop isn't updated
const deletion = computed(() => {
  const on = (kept.value ?? props.schoolClass)?.deletes_on
  if (!on || !overview.value?.learners.length) return null
  const year = Number(on.slice(0, 4))
  const days = (new Date(year, 0, 1) - new Date()) / (24 * 60 * 60 * 1000)
  return days > WARN_DAYS ? null : { year, ended: days <= 0 }
})

async function keepAnotherYear() {
  const { name, grade, year } = kept.value ?? props.schoolClass
  try {
    kept.value = await api.updateClass(props.schoolClass.id, { name, grade, year: year + 1 })
  } catch (e) {
    error.value = e.message
  }
}

onMounted(load)
</script>

<template>
  <section class="class-view">
    <header class="page-head">
      <div>
        <h1>
          {{ schoolClass ? t('classView.titleFor', { name: schoolClass.name }) : t('classView.title') }}
        </h1>
        <p v-if="overview?.learners.length" class="sub">
          {{ t('classView.subtitle', { count: overview.learners.length, skills: overview.skills.length }) }}
        </p>
      </div>
      <button v-if="overview?.learners.length" type="button" @click="download">
        <Icon name="download" />
        {{ t('classView.download') }}
      </button>
    </header>

    <p v-if="error" role="alert" class="error">
      {{ error }}
      <button type="button" @click="load">{{ t('app.tryAgain') }}</button>
    </p>

    <div v-if="deletion" role="status" class="retention">
      <p>
        {{
          deletion.ended
            ? t('classView.retention.ended', { count: overview.learners.length })
            : t('classView.retention.soon', { year: deletion.year, count: overview.learners.length })
        }}
      </p>
      <button type="button" @click="keepAnotherYear">
        {{ t('classView.retention.keep', { year: deletion.year }) }}
      </button>
    </div>

    <template v-if="overview">
      <p v-if="!overview.learners.length" class="empty">{{ t('classView.empty') }}</p>

      <template v-else>
        <dl class="stats">
          <div v-for="stat in stats" :key="stat.key" class="stat">
            <dt>{{ t(`classView.stats.${stat.key}`) }}</dt>
            <dd class="figure">{{ stat.value }}</dd>
            <dd class="note">{{ stat.note }}</dd>
          </div>
        </dl>

        <div class="columns">
          <section class="panel">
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
                    <Icon name="presentation" />
                    {{ t('classView.teachGroup') }}
                  </button>
                  <button
                    type="button"
                    @click="emit('teach', { skillId: group.skill_id, worksheet: true })"
                  >
                    <Icon name="printer" />
                    {{ t('app.worksheet') }}
                  </button>
                </p>
              </li>
            </ul>
          </section>

          <section v-if="overview.mistake_groups?.length" class="panel">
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
                    <Icon name="presentation" />
                    {{ t('classView.teachWith', { skill: skillNames[group.skill_id] ?? t('classView.thisSkill') }) }}
                  </button>
                  <button
                    type="button"
                    @click="emit('teach', { skillId: group.skill_id, worksheet: true })"
                  >
                    <Icon name="printer" />
                    {{ t('app.worksheet') }}
                  </button>
                </p>
              </li>
            </ul>
          </section>
        </div>

        <!-- The mark book: like the teacher's own, a ruled grid with the red margin
             line between the names and the marks. -->
        <section class="panel markbook">
          <header class="markbook-head">
            <h2 id="markbook-title">{{ t('classView.markbook') }}</h2>
            <p class="legend" aria-hidden="true">
              <span v-for="(s, key) in STATUS" :key="key">
                <span :class="['mark', key]"></span> {{ s.label }}
              </span>
              <span><span class="mark mastered checked"></span> {{ t('classView.byCheck') }}</span>
            </p>
          </header>
          <div class="scroll" role="region" aria-labelledby="markbook-title" tabindex="0">
            <table>
              <thead>
                <tr class="grade-row">
                  <td class="who"></td>
                  <th v-for="g in grades" :key="g.grade" :colspan="g.span" scope="colgroup">
                    {{ t('app.grade', { grade: g.grade }) }}
                  </th>
                  <td></td>
                </tr>
                <tr>
                  <th scope="col" class="who">{{ t('classView.learner') }}</th>
                  <th v-for="skill in overview.skills" :key="skill.id" scope="col" class="skill">
                    <span :title="skill.name">{{ skill.name }}</span>
                  </th>
                  <th scope="col" class="total">{{ t('classView.masteredCol') }}</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="learner in overview.learners" :key="learner.id" class="row">
                  <th scope="row" class="who">
                    <span aria-hidden="true">{{ AVATARS[learner.avatar] ?? '🙂' }}</span>
                    {{ learner.nickname }}
                  </th>
                  <td v-for="skill in overview.skills" :key="skill.id">
                    <span
                      :class="['mark', learner.statuses[skill.id], { checked: learner.checked?.[skill.id] }]"
                      :title="t('classView.skillStatus', { skill: skill.name, status: markLabel(learner, skill) })"
                      aria-hidden="true"
                    ></span>
                    <span class="visually-hidden">{{ markLabel(learner, skill) }}</span>
                  </td>
                  <td class="total">{{ learner.mastered }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <p class="hint">{{ t('classView.downloadHint') }}</p>
        </section>

        <section>
          <h2>{{ t('classView.each') }}</h2>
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
              <div v-if="learner.mistakes.length" class="mistakes">
                <h4>{{ t('classView.keepsMaking') }}</h4>
                <ul>
                  <li v-for="m in learner.mistakes" :key="m.id">
                    {{ m.note }}
                    <span class="count">{{ t('classView.recently', { count: m.problems }) }}</span>
                  </li>
                </ul>
              </div>
            </li>
          </ul>
        </section>
      </template>
    </template>
  </section>
</template>

<style scoped>
.class-view {
  display: grid;
  gap: 24px;
}

/* Grid items won't shrink below their content otherwise: the mark book scrolls instead. */
.class-view > *,
.markbook > * {
  min-inline-size: 0;
}

h1,
h2,
h3,
h4 {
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

h3,
h4 {
  font-size: 15px;
}

.page-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-end;
  gap: 12px 24px;
}

.sub,
.hint,
.note,
.count,
.grade {
  color: var(--muted);
}

.sub,
.hint {
  margin: 4px 0 0;
  font-size: 14px;
}

.empty {
  margin: 0;
}

/* Figures: a label, the number, a line of what it means. */
.stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 12px;
  margin: 0;
}

.stat,
.panel,
.learner {
  border: 1px solid var(--hairline);
  border-radius: 14px;
  background: var(--surface);
}

.stat {
  display: grid;
  gap: 4px;
  padding: 16px 20px;
}

.stat dt {
  color: var(--text-2);
  font-size: 14px;
}

.stat dd {
  margin: 0;
}

.figure {
  font-size: 30px;
  font-weight: 500;
  line-height: 1.1;
  font-variant-numeric: tabular-nums;
}

.stat .note {
  font-size: 13px;
}

.columns {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 380px), 1fr));
  gap: 12px;
  align-items: start;
}

.panel {
  padding: 20px;
}

.groups,
.learners,
.names {
  list-style: none;
  margin: 0;
  padding: 0;
}

.groups {
  display: grid;
  margin-block-start: 12px;
}

.group {
  display: grid;
  gap: 8px;
  padding-block: 12px;
  border-block-start: 1px solid var(--hairline);
}

.group:last-child {
  padding-block-end: 0;
}

.group .note {
  margin: 0;
  color: var(--text);
}

.grade {
  margin-inline-start: 6px;
  font-size: 13px;
  font-weight: 400;
}

.names {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 16px;
  color: var(--text-2);
}

.group-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 0;
}

/* The mark book. */
.markbook {
  display: grid;
  gap: 16px;
  padding-inline: 0;
}

.markbook-head,
.markbook > .hint {
  padding-inline: 20px;
}

.markbook-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px 24px;
}

.markbook > .hint {
  margin: 0;
}

.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin: 0;
  color: var(--text-2);
  font-size: 13px;
}

.scroll {
  position: relative; /* holds the cells' hidden labels, so they scroll with it */
  overflow-x: auto;
  border-block: 1px solid var(--hairline);
}

table {
  border-collapse: separate;
  border-spacing: 0;
  font-size: 13px;
}

th,
td {
  padding: 0;
  text-align: center;
  font-weight: 400;
}

thead th {
  color: var(--muted);
}

.grade-row th {
  padding: 8px 4px 0;
  border-inline-start: 1px solid var(--hairline);
  text-align: start;
  padding-inline-start: 8px;
}

/* Skill names stand up, as in a mark book's column headings. */
.skill {
  vertical-align: bottom;
  padding: 8px 0;
}

.skill span {
  display: block;
  margin-inline: auto;
  max-block-size: 160px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  writing-mode: vertical-rl;
  transform: rotate(180deg);
}

tbody td {
  inline-size: 30px;
  min-inline-size: 30px;
  block-size: 40px;
  border-block-start: 1px solid var(--hairline);
}

/* The names column stays put while the marks scroll; the red margin line divides them. */
.who {
  position: sticky;
  inset-inline-start: 0;
  z-index: 1;
  min-inline-size: 168px;
  padding: 0 16px 0 20px;
  border-inline-end: 2px solid var(--margin);
  background: var(--surface);
  text-align: start;
  white-space: nowrap;
}

tbody .who {
  border-block-start: 1px solid var(--hairline);
  color: var(--text);
  font-size: 15px;
}

thead .who {
  vertical-align: bottom;
  padding-block-end: 8px;
}

.total {
  min-inline-size: 72px;
  padding-inline: 12px 20px;
  text-align: end;
  font-variant-numeric: tabular-nums;
}

thead .total {
  vertical-align: bottom;
  padding-block-end: 8px;
}

tbody .total {
  border-block-start: 1px solid var(--hairline);
  font-size: 15px;
}

@media (hover: hover) {
  tbody .row:hover :is(td, th) {
    background: var(--raised);
  }
}

/* Filled, half-filled and empty circles, so status doesn't rely on colour. */
.mark {
  display: inline-block;
  inline-size: 12px;
  block-size: 12px;
  border: 2px solid currentColor;
  border-radius: 50%;
  vertical-align: -1px;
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
  color: var(--rule);
}

/* Each learner. */
.learners {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr));
  gap: 12px;
  margin-block-start: 12px;
}

.learner {
  display: grid;
  align-content: start;
  gap: 8px;
  padding: 16px 20px;
}

.summary {
  margin: 0;
  color: var(--text-2);
}

.mistakes ul {
  /* Solid bullets: a hollow circle would look like the "not started" mark. */
  list-style: disc;
  margin: 4px 0 0;
  padding-inline-start: 20px;
  display: grid;
  gap: 4px;
}

.error {
  margin: 0;
  color: var(--try);
}

.retention {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
  border-radius: 8px;
  background: var(--try-soft);
}

.retention p {
  flex: 1 1 24rem;
  margin: 0;
}
</style>
