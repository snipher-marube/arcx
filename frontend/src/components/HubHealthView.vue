<script setup>
// How the hub is doing (GET /api/hub/health, behind the grown-ups PIN): version,
// packs in use, storage, how long it has run, battery and the last county export.
import { computed, onMounted, ref } from 'vue'
import { api } from '../lib/api.js'
import { t } from '../lib/i18n.js'

const LOW_SPACE = 0.1 // under a tenth of the disk free: warn
const health = ref(null)
const error = ref('')

const gb = (bytes) => (bytes / 1e9).toFixed(1)
const mb = (bytes) => Math.max(1, Math.round(bytes / 1e6))

function runningFor(seconds) {
  const days = Math.floor(seconds / 86400)
  const hours = Math.floor((seconds % 86400) / 3600)
  if (days) return t('health.days', { count: days, hours })
  if (hours) return t('health.hours', { count: hours, minutes: Math.floor((seconds % 3600) / 60) })
  return t('health.minutes', { count: Math.floor(seconds / 60) })
}

const rows = computed(() => {
  const h = health.value
  if (!h) return []
  const pack = (kind) => h.packs.find((p) => p.kind === kind)
  const s = h.storage
  return [
    [t('health.version'), h.version],
    [t('health.running'), runningFor(h.uptime_seconds)],
    ...['content', 'audio', 'app'].map((kind) => {
      const p = pack(kind)
      return [t(`packs.kinds.${kind}`), p ? `${p.id} ${p.version}` : t('packs.builtIn')]
    }),
    [t('health.storage'), t('health.free', { free: gb(s.free_bytes), total: gb(s.total_bytes), data: mb(s.database_bytes) })],
    [
      t('health.battery'),
      h.battery
        ? t(h.battery.charging ? 'health.charging' : 'health.onBattery', { percent: h.battery.percent })
        : t('health.mains'),
    ],
    [t('health.lastExport'), h.last_export ? new Date(h.last_export).toLocaleString() : t('health.never')],
  ]
})

const lowSpace = computed(() => {
  const s = health.value?.storage
  return s ? s.free_bytes < LOW_SPACE * s.total_bytes : false
})

async function load() {
  error.value = ''
  try {
    health.value = await api.hubHealth()
  } catch (e) {
    error.value = e.message
  }
}

onMounted(load)
</script>

<template>
  <section class="health">
    <header>
      <h1>{{ t('health.title') }}</h1>
    </header>

    <p v-if="error" role="alert" class="error">
      {{ error }}
      <button type="button" @click="load">{{ t('app.tryAgain') }}</button>
    </p>
    <p v-if="lowSpace" role="status" class="warn">{{ t('health.lowSpace') }}</p>

    <dl v-if="health">
      <template v-for="[label, value] in rows" :key="label">
        <dt>{{ label }}</dt>
        <dd>{{ value }}</dd>
      </template>
    </dl>
  </section>
</template>

<style scoped>
.health {
  display: grid;
  gap: 16px;
  align-content: start;
}

h1 {
  margin: 0;
  font-size: 22px;
}

dl {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 8px 16px;
  margin: 0;
  padding: 16px;
  border: 1px solid var(--hairline);
  border-radius: 12px;
  background: var(--surface);
}

dt {
  color: var(--text-2);
}

dd {
  margin: 0;
}

.warn {
  margin: 0;
  padding: 12px 16px;
  border-radius: 8px;
  background: var(--try-soft);
}

.error {
  margin: 0;
  color: var(--try);
}
</style>
