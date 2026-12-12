<script setup>
// After a learner taps their card: they tap their 3 secret pictures, in order, to sign
// in (backend/services/learner_sign_in.py). No reading or typing needed.
import { ref } from 'vue'
import { AVATARS, PICTURES, api } from '../lib/api.js'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'

const props = defineProps({ learner: { type: Object, required: true } })
const emit = defineEmits(['signed-in', 'back'])

const COUNT = 3
const tapped = ref([])
const error = ref('')
const busy = ref(false)

async function tap(name) {
  if (busy.value || tapped.value.length === COUNT) return
  error.value = ''
  tapped.value = [...tapped.value, name]
  if (tapped.value.length < COUNT) return
  busy.value = true
  try {
    await api.learnerSignIn(props.learner.public_id, tapped.value)
    emit('signed-in')
  } catch (e) {
    // 401: not their pictures; 429 says how long to wait; others explain themselves.
    error.value = e.status === 401 ? t('pictures.wrong') : e.message
    tapped.value = []
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="pictures">
    <p class="who">
      <span class="avatar" aria-hidden="true">{{ AVATARS[learner.avatar] ?? '🙂' }}</span>
      {{ learner.nickname }}
    </p>
    <h1>{{ t('pictures.title') }}</h1>

    <!-- How many are tapped: never which, so no one looking on sees them. -->
    <p class="slots" role="status" :aria-label="t('pictures.tapped', { count: tapped.length })">
      <span v-for="i in COUNT" :key="i" :class="['slot', { filled: i <= tapped.length }]"></span>
    </p>
    <p v-if="error" role="alert" class="error">{{ error }}</p>

    <div class="grid" role="group" :aria-label="t('pictures.title')">
      <button
        v-for="(emoji, name) in PICTURES"
        :key="name"
        type="button"
        class="picture"
        :disabled="busy"
        :aria-label="t(`pictures.names.${name}`)"
        @click="tap(name)"
      >
        <span aria-hidden="true">{{ emoji }}</span>
      </button>
    </div>

    <div class="actions">
      <button v-if="tapped.length" type="button" class="quiet" @click="tapped = []">
        {{ t('pictures.again') }}
      </button>
      <button type="button" class="quiet" @click="emit('back')">
        <Icon name="arrow-left" /> {{ t('pictures.notMe') }}
      </button>
    </div>
  </section>
</template>

<style scoped>
.pictures {
  display: grid;
  gap: 16px;
  justify-items: center;
  text-align: center;
}

.who {
  display: grid;
  justify-items: center;
  gap: 4px;
  margin: 0;
  font-size: 1.2rem;
  font-weight: 600;
}

.avatar {
  font-size: 3rem;
  line-height: 1;
}

h1 {
  margin: 0;
}

.slots {
  display: flex;
  gap: 12px;
  margin: 0;
}

.slot {
  inline-size: 20px;
  block-size: 20px;
  border: 2px solid var(--border);
  border-radius: 50%;
}

.slot.filled {
  border-color: var(--brand);
  background: var(--brand);
}

.grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  inline-size: min(100%, 26rem);
}

.picture {
  aspect-ratio: 1;
  border-radius: 16px;
  font-size: 2.6rem;
}

.actions {
  display: flex;
  gap: 12px;
}

.error {
  margin: 0;
  color: var(--try);
  font-weight: 600;
}
</style>
