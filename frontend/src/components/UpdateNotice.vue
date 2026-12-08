<script setup>
// "A new version is out", for teachers and parents. On the Windows app, "Update now"
// downloads, checks and installs it; this page then waits for the new version to
// start and reloads itself. Elsewhere it shows how to update by hand.
// See backend/services/update_installer.py.
import { computed, onBeforeUnmount, ref } from 'vue'
import { api } from '../lib/api.js'
import { t } from '../lib/i18n.js'

const props = defineProps({
  status: { type: Object, required: true }, // GET /api/update, with `available` set
  // How long to wait for the new version before saying what to do by hand.
  restartTimeout: { type: Number, default: 5 * 60 * 1000 },
  pollEvery: { type: Number, default: 1500 },
})

const update = computed(() => props.status.available)
const windowsInstaller = computed(() => update.value.download_url.endsWith('.exe'))
const aptCommand = computed(() => `sudo apt install ./${update.value.download_url.split('/').pop()}`)

// idle | downloading | installing | failed | slow
const state = ref(props.status.install?.state ?? 'idle')
const percent = ref(props.status.install?.percent ?? null)
const message = ref(props.status.install?.message ?? '')
let timer = null
let waitingSince = 0

function stopPolling() {
  clearTimeout(timer)
  timer = null
}

function poll(fn) {
  stopPolling()
  timer = setTimeout(fn, props.pollEvery)
}

// While downloading, the tutor reports progress. Once the installer runs, the tutor
// closes, so failed requests are expected: keep asking until the new version answers.
async function watch() {
  try {
    const now = await api.updateStatus()
    if (now.current === update.value.version) {
      window.location.reload()
      return
    }
    if (state.value !== 'installing') {
      state.value = now.install.state
      percent.value = now.install.percent
      message.value = now.install.message ?? ''
      if (state.value === 'failed') return
      if (state.value === 'installing') waitingSince = Date.now()
    }
  } catch {
    if (state.value !== 'installing') {
      state.value = 'installing'
      waitingSince = Date.now()
    }
  }
  if (state.value === 'installing' && Date.now() - waitingSince > props.restartTimeout) {
    state.value = 'slow'
    return
  }
  poll(watch)
}

async function updateNow() {
  message.value = ''
  try {
    await api.installUpdate()
    state.value = 'downloading'
    percent.value = 0
    poll(watch)
  } catch (e) {
    state.value = 'failed'
    message.value = e.message
  }
}

// Opened while an update is already going (another tab, or a reload).
if (state.value === 'downloading' || state.value === 'installing') {
  waitingSince = Date.now()
  poll(watch)
}

onBeforeUnmount(stopPolling)
</script>

<template>
  <div class="update" :aria-busy="state === 'downloading' || state === 'installing'">
    <p>
      <strong>ARC<sub>x</sub> {{ t('update.available', { version: update.version }) }}</strong>
      {{ t('update.current', { current: status.current }) }}
    </p>

    <template v-if="status.can_install">
      <p v-if="state === 'downloading'" role="status">
        {{ t('update.downloading', { percent: percent ?? 0 }) }}
      </p>
      <p v-else-if="state === 'installing'" role="status">
        {{ t('update.installing') }} ARC<sub>x</sub>
        {{ t('update.installingAfter', { version: update.version }) }}
      </p>
      <p v-else-if="state === 'slow'" role="alert">
        {{ t('update.slow') }} ARC<sub>x</sub> {{ t('update.slowAfter') }}
      </p>
      <template v-else>
        <p v-if="state === 'failed'" role="alert" class="error">{{ message }}</p>
        <button type="button" class="primary" @click="updateNow">{{ t('update.now') }}</button>
        <p v-if="state === 'failed'">
          {{ t('update.or') }} <a :href="update.download_url">{{ t('update.downloadLink') }}</a>
          {{ t('update.openYourself') }}
        </p>
        <p v-else class="hint">
          {{ t('update.stopFirst') }}
        </p>
      </template>
    </template>

    <p v-else-if="windowsInstaller">
      <a :href="update.download_url">{{ t('update.download') }}</a>{{ t('update.windowsSteps') }}
    </p>
    <template v-else>
      <p>
        <a :href="update.download_url">{{ t('update.download') }}</a>{{ t('update.linuxSteps') }}
      </p>
      <code>{{ aptCommand }}</code>
    </template>

    <p>
      <a :href="update.page_url" target="_blank" rel="noopener">{{
        t('update.whatsNew', { version: update.version })
      }}</a>
    </p>
  </div>
</template>

<style scoped>
.update {
  display: grid;
  gap: 0.4rem;
  justify-items: start;
  margin-block: 0.8rem;
  padding: 0.8rem 1rem;
  border: 1px solid var(--border);
  border-radius: 16px;
  background: var(--surface);
  color: var(--text);
  font-size: 0.9rem;
}

.update p {
  margin: 0;
}

.update a {
  color: var(--brand);
  font-weight: 600;
}

.update code {
  padding: 0.4rem 0.6rem;
  border-radius: 8px;
  background: var(--bg);
  overflow-wrap: anywhere;
}

.hint {
  color: var(--muted);
}

.error {
  color: var(--try);
  font-weight: 600;
  overflow-wrap: anywhere;
}
</style>
