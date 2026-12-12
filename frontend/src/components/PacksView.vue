<script setup>
// Content packs on this hub (GET /api/packs): what is in use, import a new pack from a
// file or a USB stick, and go back to the one before. The hub verifies every pack;
// a refused one changes nothing and its reason is shown. See docs/PACKS.md.
import { onMounted, ref } from 'vue'
import { api } from '../lib/api.js'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'

const packs = ref(null)
const usb = ref(null) // paths found on USB sticks, once looked for
const status = ref('')
const error = ref('')
const busy = ref(false)

const describe = (p) =>
  t('packs.pack', { id: p.id, version: p.version, date: new Date(p.imported_at).toLocaleDateString() })
const fileName = (path) => path.split(/[\\/]/).pop()

async function run(action, done) {
  busy.value = true
  error.value = ''
  status.value = ''
  try {
    status.value = done(await action())
    packs.value = await api.packs()
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

const imported = (res) =>
  t(res.kind === 'app' ? 'packs.importedApp' : 'packs.imported', { id: res.pack.id, version: res.pack.version })

function upload(event) {
  const file = event.target.files[0]
  event.target.value = '' // choosing the same file again imports it again
  if (file) run(() => api.uploadPack(file), imported)
}

async function lookOnUsb() {
  error.value = ''
  try {
    usb.value = await api.usbPacks()
  } catch (e) {
    error.value = e.message
  }
}

onMounted(() => run(async () => null, () => '')) // run() loads the packs after its action
</script>

<template>
  <section class="packs">
    <header>
      <h1>{{ t('packs.title') }}</h1>
      <p class="lead">{{ t('packs.lead', { version: packs?.app_version ?? '…' }) }}</p>
    </header>

    <p v-if="busy" role="status" class="muted">{{ packs ? t('packs.importing') : t('packs.loading') }}</p>
    <p v-if="status" role="status" class="done">{{ status }}</p>
    <p v-if="error" role="alert" class="error">{{ error }}</p>

    <article v-for="k in packs?.kinds ?? []" :key="k.kind" class="kind">
      <h2>{{ t(`packs.kinds.${k.kind}`) }}</h2>
      <dl>
        <dt>{{ t('packs.active') }}</dt>
        <dd>{{ k.active ? describe(k.active) : t('packs.builtIn') }}</dd>
        <template v-if="k.active">
          <dt>{{ t('packs.previous') }}</dt>
          <dd>{{ k.previous ? describe(k.previous) : t('packs.builtIn') }}</dd>
        </template>
      </dl>
      <button
        v-if="k.active"
        type="button"
        :disabled="busy"
        @click="run(() => api.rollbackPack(k.kind), () => t('packs.rolledBack'))"
      >
        <Icon name="arrow-left" /> {{ t('packs.rollback') }}
      </button>
    </article>

    <div class="import">
      <label class="file" :class="{ disabled: busy }">
        <Icon name="download" /> {{ t('packs.fromFile') }}
        <input type="file" accept=".arcxpack" :disabled="busy" @change="upload" />
      </label>
      <button type="button" :disabled="busy" @click="lookOnUsb">
        <Icon name="search" /> {{ t('packs.fromUsb') }}
      </button>
    </div>

    <template v-if="usb">
      <p v-if="!usb.length" class="muted">{{ t('packs.usbNone') }}</p>
      <ul v-else class="usb">
        <li v-for="path in usb" :key="path">
          <span :title="path">{{ fileName(path) }}</span>
          <button type="button" :disabled="busy" @click="run(() => api.importUsbPack(path), imported)">
            {{ t('packs.import') }}
          </button>
        </li>
      </ul>
    </template>
  </section>
</template>

<style scoped>
.packs {
  display: grid;
  gap: 16px;
  inline-size: min(100%, 40rem);
}

h1,
h2,
.lead,
dl,
dd {
  margin: 0;
}

h1 {
  font-size: 22px;
}

h2 {
  font-size: 17px;
}

.kind {
  display: grid;
  gap: 8px;
  justify-items: start;
  padding: 16px;
  border: 1px solid var(--hairline);
  border-radius: 12px;
  background: var(--surface);
}

dl {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 4px 12px;
}

dt {
  color: var(--text-2);
}

.import {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

/* The file input is hidden inside a label that looks like the other buttons. */
.file {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-block-size: 36px;
  padding: 0 14px;
  border: 1px solid var(--hairline);
  border-radius: 8px;
  background: var(--surface);
  cursor: pointer;
}

.file:focus-within {
  outline: 2px solid var(--brand);
  outline-offset: 2px;
}

.file input {
  position: absolute;
  inset: 0;
  opacity: 0;
  cursor: pointer;
}

.file.disabled {
  opacity: 0.5;
}

.usb {
  display: grid;
  gap: 8px;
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

.done {
  color: var(--brand);
  font-weight: 600;
}

.error {
  color: var(--try);
  font-weight: 600;
}
</style>
