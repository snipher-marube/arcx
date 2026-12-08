<script setup>
// Asks for the grown-ups PIN when the hub has one (see backend/services/hub_pin.py).
// A password field with a number keyboard on phones: the PIN may start with 0,
// which NumberPad drops.
import { ref } from 'vue'
import { api } from '../lib/api.js'
import { t } from '../lib/i18n.js'

const emit = defineEmits(['unlocked'])

const pin = ref('')
const error = ref('')
const busy = ref(false)

async function unlock() {
  error.value = ''
  busy.value = true
  try {
    await api.unlockHub(pin.value)
    emit('unlocked')
  } catch (e) {
    // 429 says how long to wait; other errors explain themselves.
    error.value = e.status === 401 ? t('pin.wrong') : e.message
    pin.value = ''
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <form class="pin" @submit.prevent="unlock">
    <label for="grown-ups-pin">{{ t('pin.label') }}</label>
    <input
      id="grown-ups-pin"
      v-model="pin"
      type="password"
      inputmode="numeric"
      autocomplete="off"
      maxlength="8"
      required
      pattern="[0-9]{4,8}"
      :aria-invalid="error ? 'true' : 'false'"
      :aria-describedby="error ? 'pin-error' : undefined"
    />
    <p v-if="error" id="pin-error" role="alert" class="error">{{ error }}</p>
    <button type="submit" class="primary" :disabled="busy">{{ t('pin.unlock') }}</button>
  </form>
</template>

<style scoped>
.pin {
  display: grid;
  gap: 0.6rem;
  justify-items: center;
  margin-block: 0.8rem;
  color: var(--text);
}

.pin input {
  inline-size: 10rem;
  min-block-size: 48px;
  font-size: 1.4rem;
  text-align: center;
  letter-spacing: 0.3em;
}

.error {
  margin: 0;
  color: var(--try);
  font-weight: 600;
}
</style>
