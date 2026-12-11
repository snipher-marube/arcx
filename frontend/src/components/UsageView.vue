<script setup>
// School usage, for the head teacher: minutes practised and sessions per class per
// week, from GET /api/usage. Computed on the hub. Below, sending weekly totals to the
// county (ExportPanel), off unless the hub is set up for it.
import { onMounted, ref, watch } from 'vue'
import { api } from '../lib/api.js'
import { t } from '../lib/i18n.js'
import ExportPanel from './ExportPanel.vue'

const WEEKS = [4, 8, 13, 26]
const weeks = ref(8)
const usage = ref(null)
const error = ref('')

// "9 Mar": the Monday a week starts on. Noon, so no time zone moves it to another day.
const monday = (iso) =>
  new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })

async function load() {
  error.value = ''
  try {
    usage.value = await api.usage(weeks.value)
  } catch (e) {
    error.value = e.message
  }
}

onMounted(load)
watch(weeks, load)
</script>

<template>
  <section class="usage">
    <header>
      <h1>{{ t('usage.title') }}</h1>
      <p class="lead">{{ t('usage.lead', { minutes: usage?.break_minutes ?? 5 }) }}</p>
      <label>
        {{ t('usage.show') }}
        <select v-model.number="weeks">
          <option v-for="n in WEEKS" :key="n" :value="n">{{ t('usage.weeks', { count: n }) }}</option>
        </select>
      </label>
    </header>

    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-else-if="!usage" class="muted">{{ t('usage.loading') }}</p>

    <template v-else>
    <article v-for="c in usage.classes" :key="c.id" class="class">
      <h2>{{ c.name }}</h2>
      <table>
        <thead>
          <tr>
            <th scope="col">{{ t('usage.week') }}</th>
            <th scope="col" class="num">{{ t('usage.minutes') }}</th>
            <th scope="col" class="num">{{ t('usage.sessions') }}</th>
            <th scope="col" class="num">{{ t('usage.learners') }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="w in c.weeks" :key="w.week">
            <th scope="row">{{ monday(w.week) }}</th>
            <td class="num">{{ w.minutes }}</td>
            <td class="num">{{ w.sessions }}</td>
            <td class="num">{{ t('usage.ofLearners', { n: w.learners, total: c.learners }) }}</td>
          </tr>
        </tbody>
      </table>
    </article>
    </template>

    <ExportPanel />
  </section>
</template>

<style scoped>
.usage {
  display: grid;
  gap: 20px;
  inline-size: min(100%, 40rem);
}

header {
  display: grid;
  gap: 8px;
}

h1,
h2,
.lead {
  margin: 0;
}

h1 {
  font-size: 22px;
}

h2 {
  font-size: 17px;
}

label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 600;
}

.class {
  display: grid;
  gap: 8px;
  padding: 16px;
  border: 1px solid var(--hairline);
  border-radius: 12px;
  background: var(--surface);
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
}

.num {
  text-align: end;
}

.error {
  color: var(--try);
  font-weight: 600;
}
</style>
