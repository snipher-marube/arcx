<script setup>
// Send weekly class totals to the county (GET /api/exports): save the locked file on a
// USB stick, or upload it when the hub is online. Off unless the hub is set up for it;
// the hub decides, and this only shows what it says. See docs/CHILD_SAFETY.md.
import { onMounted, ref } from 'vue'
import { api } from '../lib/api.js'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'

const info = ref(null)
const usb = ref(null) // stick folders, once looked for
const status = ref('')
const error = ref('')
const busy = ref(false)

const fileName = (path) => path.split(/[\\/]/).pop()

async function run(action, done) {
  busy.value = true
  error.value = ''
  status.value = ''
  try {
    const res = await action()
    if (res) status.value = res.summaries ? t(done, { count: res.summaries }) : t('usage.export.nothing')
    info.value = await api.exports()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

async function lookOnUsb() {
  error.value = ''
  try {
    usb.value = await api.exportUsbFolders()
  } catch (e) {
    error.value = e.message
  }
}

onMounted(() => run(async () => null))
</script>

<template>
  <article class="export">
    <h2>{{ t('usage.export.title') }}</h2>
    <p class="muted">{{ t('usage.export.lead') }}</p>

    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <template v-if="info">
      <p v-if="info.off === 'off'">{{ t('usage.export.off') }}</p>
      <p v-else-if="info.off">{{ t('usage.export.noKey') }}</p>
      <template v-else>
        <p>{{ info.waiting ? t('usage.export.waiting', { count: info.waiting }) : t('usage.export.nothing') }}</p>
        <p v-if="status" role="status" class="done">{{ status }}</p>
        <div class="actions">
          <button type="button" :disabled="busy" @click="lookOnUsb">
            <Icon name="download" /> {{ t('usage.export.toUsb') }}
          </button>
          <button v-if="info.can_upload" type="button" :disabled="busy" @click="run(api.uploadExport, 'usage.export.uploaded')">
            <Icon name="upload" /> {{ t('usage.export.upload') }}
          </button>
        </div>
        <details class="key">
          <summary>{{ t('usage.export.hubKey') }}</summary>
          <p class="muted">{{ t('usage.export.hubKeyHelp') }}</p>
          <code>{{ info.hub_key }}</code>
        </details>
        <template v-if="usb">
          <p v-if="!usb.length" class="muted">{{ t('usage.export.usbNone') }}</p>
          <ul v-else class="usb">
            <li v-for="path in usb" :key="path">
              <span :title="path">{{ fileName(path) }}</span>
              <button type="button" :disabled="busy" @click="run(() => api.exportToUsb(path), 'usage.export.saved')">
                {{ t('usage.export.save') }}
              </button>
            </li>
          </ul>
        </template>
      </template>
    </template>
  </article>
</template>

<style scoped>
.export {
  display: grid;
  gap: 8px;
  justify-items: start;
  padding: 16px;
  border: 1px solid var(--hairline);
  border-radius: 12px;
  background: var(--surface);
}

h2,
p {
  margin: 0;
}

h2 {
  font-size: 17px;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.usb {
  display: grid;
  gap: 8px;
  inline-size: 100%;
  margin: 0;
  padding: 0;
  list-style: none;
}

.usb li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}

.usb span {
  overflow-wrap: anywhere;
}

.key code {
  overflow-wrap: anywhere;
  user-select: all;
}

.done {
  color: var(--brand);
  font-weight: 600;
}

.error {
  color: var(--try);
  font-weight: 600;
}
</style>
