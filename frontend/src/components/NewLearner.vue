<script setup>
// A grown-up makes a learner's card: nickname (never a real name) and animal. The new
// card comes back with its 3 secret pictures, to show the child (LearnerPictures.vue).
import { computed, ref } from 'vue'
import { AVATARS, api } from '../lib/api.js'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'

const props = defineProps({ classId: { type: Number, default: null } })
const emit = defineEmits(['created'])

const nickname = ref('')
const avatar = ref('lion')
const formError = ref('')
const saving = ref(false)
const describedBy = computed(() => (formError.value ? 'nickname-hint nickname-error' : 'nickname-hint'))

async function add(event) {
  formError.value = ''
  if (!event.target.checkValidity()) {
    formError.value = t('picker.nicknameRule')
    return
  }
  saving.value = true
  try {
    emit('created', await api.createLearner(nickname.value.trim(), avatar.value, props.classId))
    nickname.value = ''
  } catch (e) {
    formError.value =
      e.status === 409
        ? t('picker.nicknameTaken')
        : e.status === 422
          ? t('picker.nicknameRule')
          : e.message
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <form class="new" novalidate @submit.prevent="add">
    <h2>{{ t('learners.add') }}</h2>

    <div class="field">
      <label for="nickname">{{ t('learners.nickname') }}</label>
      <span id="nickname-hint" class="hint">{{ t('learners.nicknameHint') }}</span>
      <input
        id="nickname"
        v-model="nickname"
        name="nickname"
        required
        maxlength="20"
        autocomplete="off"
        :aria-describedby="describedBy"
        :aria-invalid="formError ? 'true' : 'false'"
      />
      <p v-if="formError" id="nickname-error" class="error">
        <Icon name="warning" /><span class="visually-hidden">{{ t('app.error') }}</span> {{ formError }}
      </p>
    </div>

    <fieldset class="avatars">
      <legend>{{ t('learners.pickAnimal') }}</legend>
      <label v-for="(emoji, name) in AVATARS" :key="name" class="avatar-choice">
        <input v-model="avatar" type="radio" name="avatar" :value="name" />
        <span class="avatar" aria-hidden="true">{{ emoji }}</span>
        <span class="visually-hidden">{{ t(`avatars.${name}`) }}</span>
      </label>
    </fieldset>

    <button type="submit" class="primary" :disabled="saving">{{ t('learners.make') }}</button>
  </form>
</template>

<style scoped>
.new {
  display: grid;
  gap: 12px;
  text-align: start;
}

.new h2 {
  margin: 0;
  font-size: 1rem;
}

.field {
  display: grid;
  gap: 4px;
}

.hint {
  color: var(--muted);
  font-size: 0.85rem;
}

.error {
  margin: 0;
  color: var(--try);
  font-weight: 600;
}

.avatars {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 0;
  padding: 0;
  border: 0;
}

.avatars legend {
  margin-block-end: 6px;
}

.avatar-choice {
  position: relative;
}

.avatar-choice input {
  position: absolute;
  opacity: 0;
}

.avatar-choice .avatar {
  display: grid;
  place-items: center;
  inline-size: 3rem;
  block-size: 3rem;
  border: 3px solid transparent;
  border-radius: 12px;
  font-size: 2rem;
}

.avatar-choice input:checked + .avatar {
  border-color: var(--brand);
  background: var(--brand-soft);
}

.avatar-choice input:focus-visible + .avatar {
  outline: 4px solid var(--focus);
  outline-offset: 2px;
}
</style>
