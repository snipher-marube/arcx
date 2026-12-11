<script setup>
// The term report for a class, from GET /api/classes/{id}/report. Teachers start the
// pre or post assessment for the class here, then print the report (browser print to
// PDF, A4). Nicknames only, never full names.
import { computed, onMounted, ref, watch } from 'vue'
import { api } from '../lib/api.js'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'

const props = defineProps({ schoolClass: { type: Object, default: null } })

// Kenyan school terms: January-April, May-August, September-December.
const thisYear = new Date().getFullYear()
const thisTerm = `${thisYear}-T${Math.floor(new Date().getMonth() / 4) + 1}`
const TERMS = [thisYear, thisYear - 1].flatMap((y) => [3, 2, 1].map((n) => `${y}-T${n}`))

const classId = ref(null)
const term = ref(thisTerm)
const report = ref(null)
const error = ref('')
const started = ref('')
const grade = ref(1) // for a class with no grade yet: saved on the class when starting
const busy = ref(false)

const subtaskName = (id) => t(`report.subtasks.${id}`)
const score = (s) => (s ? `${s.correct} / ${s.total}` : '–')
const date = (iso) => new Date(iso).toLocaleDateString()
const minutes = computed(() => report.value?.learners.reduce((sum, lr) => sum + lr.minutes, 0) ?? 0)

async function load() {
  error.value = ''
  try {
    classId.value ??= props.schoolClass?.id ?? (await api.classes())[0]?.id
    report.value = classId.value ? await api.termReport(classId.value, term.value) : null
  } catch (e) {
    error.value = e.message
  }
}

async function start(kind) {
  busy.value = true
  error.value = ''
  try {
    // The assessment asks the class grade's questions, so a class without one gets it first.
    if (!report.value.grade) {
      const { name, year } = (await api.classes()).find((c) => c.id === classId.value)
      await api.updateClass(classId.value, { name, year, grade: grade.value })
      report.value = { ...report.value, grade: grade.value }
    }
    const res = await api.startClassAssessment(classId.value, kind, term.value)
    started.value = t('report.started', { started: res.started, skipped: res.skipped })
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

const print = () => window.print()

onMounted(load)
watch(term, () => ((started.value = ''), load()))
</script>

<template>
  <section class="report">
    <header class="no-print">
      <label>
        {{ t('report.term') }}
        <select v-model="term">
          <option v-for="tm in TERMS" :key="tm" :value="tm">{{ tm }}</option>
        </select>
      </label>
      <label v-if="report && !report.grade">
        {{ t('report.grade') }}
        <select v-model.number="grade">
          <option v-for="g in [1, 2, 3]" :key="g" :value="g">{{ t('app.grade', { grade: g }) }}</option>
        </select>
      </label>
      <div class="actions">
        <button type="button" :disabled="busy || !report" @click="start('pre')">
          {{ t('report.startPre') }}
        </button>
        <button type="button" :disabled="busy || !report" @click="start('post')">
          {{ t('report.startPost') }}
        </button>
        <button type="button" class="primary" :disabled="!report" @click="print">
          <Icon name="printer" /> {{ t('report.print') }}
        </button>
      </div>
      <p class="muted">{{ t('report.startHelp') }}</p>
      <p v-if="started" role="status" class="started">{{ started }}</p>
    </header>

    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-else-if="!report" class="muted">{{ t('report.loading') }}</p>

    <article v-else class="sheet">
      <h1>{{ t('report.title', { name: report.class_name, term: report.term }) }}</h1>
      <p class="lead">
        {{ report.since ? t('report.since', { date: date(report.since) }) : t('report.allTime') }}
        {{ t('report.totals', { learners: report.learners.length, minutes }) }}
      </p>

      <h2>{{ t('report.learners') }}</h2>
      <p v-if="!report.learners.length" class="muted">{{ t('report.noLearners') }}</p>
      <table v-else>
        <thead>
          <tr>
            <th scope="col">{{ t('report.nickname') }}</th>
            <th scope="col" class="num">{{ t('report.minutes') }}</th>
            <th scope="col" class="num">{{ t('report.mastered') }}</th>
            <th scope="col" class="num">{{ t('report.pre') }}</th>
            <th scope="col" class="num">{{ t('report.post') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="lr in report.learners" :key="lr.nickname">
            <th scope="row">{{ lr.nickname }}</th>
            <td class="num">{{ lr.minutes }}</td>
            <td class="num">{{ t('report.ofSkills', { n: lr.mastered, total: report.skills }) }}</td>
            <td class="num">{{ score(lr.pre) }}</td>
            <td class="num">{{ score(lr.post) }}</td>
          </tr>
        </tbody>
      </table>

      <h2>{{ t('report.change') }}</h2>
      <p v-if="!report.subtasks.length" class="muted">{{ t('report.noChange') }}</p>
      <table v-else>
        <thead>
          <tr>
            <th scope="col">{{ t('report.subtask') }}</th>
            <th scope="col" class="num">{{ t('report.learnersBoth') }}</th>
            <th scope="col" class="num">{{ t('report.pre') }}</th>
            <th scope="col" class="num">{{ t('report.post') }}</th>
            <th scope="col" class="num">{{ t('report.difference') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="s in report.subtasks" :key="s.subtask">
            <th scope="row">{{ subtaskName(s.subtask) }}</th>
            <td class="num">{{ s.learners }}</td>
            <td class="num">{{ s.pre_percent }}%</td>
            <td class="num">{{ s.post_percent }}%</td>
            <td class="num">{{ s.post_percent - s.pre_percent > 0 ? '+' : '' }}{{ s.post_percent - s.pre_percent }}</td>
          </tr>
        </tbody>
      </table>

      <h2>{{ t('report.mistakes') }}</h2>
      <p v-if="!report.mistakes.length" class="muted">{{ t('report.noMistakes') }}</p>
      <ol v-else class="mistakes">
        <li v-for="m in report.mistakes" :key="m.id">
          <strong>{{ t('report.learnerCount', { count: m.learners }) }}</strong> {{ m.note }}
        </li>
      </ol>
    </article>
  </section>
</template>

<style scoped>
.report {
  display: grid;
  gap: 20px;
  inline-size: min(100%, 52rem);
}

header {
  display: grid;
  gap: 12px;
}

label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

header p,
h1,
h2,
.lead {
  margin: 0;
}

.started {
  font-weight: 600;
  color: var(--brand);
}

.error {
  color: var(--try);
  font-weight: 600;
}

.sheet {
  display: grid;
  gap: 12px;
  padding: 24px;
  border: 1px solid var(--hairline);
  border-radius: 12px;
  background: var(--surface);
}

h1 {
  font-size: 22px;
}

h2 {
  margin-block-start: 8px;
  font-size: 17px;
}

table {
  inline-size: 100%;
  border-collapse: collapse;
  font-variant-numeric: tabular-nums;
}

th,
td {
  padding: 6px 8px;
  border-block-end: 1px solid var(--hairline);
  text-align: start;
  overflow-wrap: anywhere;
}

.num {
  text-align: end;
  white-space: nowrap;
}

.mistakes {
  display: grid;
  gap: 8px;
  margin: 0;
  padding-inline-start: 1.4em;
}

/* A4, the sheet alone, in black on white. Rows and mistakes never split across pages. */
@media print {
  @page {
    size: A4;
    margin: 15mm;
  }
  .no-print {
    display: none;
  }
  .report {
    inline-size: auto;
  }
  .sheet {
    padding: 0;
    border: 0;
    color: #000;
    background: none;
    font-size: 11pt;
  }
  th,
  td {
    border-color: #999;
  }
  tr,
  li {
    break-inside: avoid;
  }
  h2 {
    break-after: avoid;
  }
}
</style>
