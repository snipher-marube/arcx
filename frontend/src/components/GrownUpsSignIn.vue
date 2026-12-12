<script setup>
// The grown-ups' own sign-in page, away from the children's cards. A PIN is always
// needed (backend/services/pins.py): on first start, the computer ARCx runs on
// chooses one, with teachers' own if wanted; after that, the PIN opens its screens.
import { onMounted, ref } from 'vue'
import { api } from '../lib/api.js'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'
import Logo from './Logo.vue'
import PinPad from './PinPad.vue'

const emit = defineEmits(['signed-in', 'exit'])

const needsSetup = ref(null) // null while asking the hub
const loadError = ref('')
const pin = ref('')
const again = ref('')
const teacherPin = ref('')
const error = ref('')
const busy = ref(false)

async function load() {
  loadError.value = ''
  try {
    needsSetup.value = (await api.hubStatus()).needs_setup
  } catch (e) {
    loadError.value = e.message
  }
}

async function setup(event) {
  error.value = ''
  if (!event.target.checkValidity()) return (error.value = t('pin.rule'))
  if (pin.value !== again.value) return (error.value = t('pin.mismatch'))
  if (teacherPin.value && teacherPin.value === pin.value) return (error.value = t('pin.sameAsTeacher'))
  busy.value = true
  try {
    await api.setupHub(pin.value, teacherPin.value)
    emit('signed-in')
  } catch (e) {
    error.value = e.message
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<template>
  <section class="sign-in">
    <p class="brand"><Logo /></p>
    <h1>{{ t('pin.title') }}</h1>

    <p v-if="loadError" role="alert" class="error">
      {{ loadError }}
      <button type="button" @click="load">{{ t('app.tryAgain') }}</button>
    </p>

    <form v-else-if="needsSetup" class="setup" novalidate @submit.prevent="setup">
      <p class="note">{{ t('pin.setupIntro') }}</p>
      <label for="new-pin">{{ t('pin.choose') }}</label>
      <input id="new-pin" v-model="pin" type="password" inputmode="numeric" autocomplete="new-password"
        maxlength="8" required pattern="[0-9]{4,8}" />
      <label for="new-pin-again">{{ t('pin.again') }}</label>
      <input id="new-pin-again" v-model="again" type="password" inputmode="numeric"
        autocomplete="new-password" maxlength="8" required pattern="[0-9]{4,8}" />
      <label for="teacher-pin">{{ t('pin.teacher') }}</label>
      <span id="teacher-pin-hint" class="note">{{ t('pin.teacherHint') }}</span>
      <input id="teacher-pin" v-model="teacherPin" type="password" inputmode="numeric"
        autocomplete="new-password" maxlength="8" pattern="[0-9]{4,8}" aria-describedby="teacher-pin-hint" />
      <p v-if="error" role="alert" class="error">{{ error }}</p>
      <button type="submit" class="primary" :disabled="busy">{{ t('pin.save') }}</button>
    </form>

    <PinPad v-else-if="needsSetup === false" @unlocked="emit('signed-in')" />

    <button type="button" class="quiet" @click="emit('exit')">
      <Icon name="arrow-left" /> {{ t('frame.exit') }}
    </button>
  </section>
</template>

<style scoped>
.sign-in {
  display: grid;
  gap: 16px;
  justify-items: center;
  text-align: center;
}

.setup {
  display: grid;
  gap: 8px;
  inline-size: min(100%, 22rem);
  text-align: start;
}

.setup input {
  min-block-size: 48px;
  font-size: 1.2rem;
  letter-spacing: 0.3em;
}

.setup .primary {
  margin-block-start: 8px;
}

.note {
  margin: 0;
  color: var(--muted);
  font-size: 0.9rem;
}

.error {
  margin: 0;
  color: var(--try);
  font-weight: 600;
}
</style>
