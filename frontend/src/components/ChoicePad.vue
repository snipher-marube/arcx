<script setup>
// Big word buttons for answers that aren't numbers (days of the week, and later
// shapes). One tap answers: the backend gets the position of the tapped word.
// A wrong choice is greyed out, so the child tries one of the others.
import { releaseFocusAfterPointer } from '../lib/focus.js'
import { t } from '../lib/i18n.js'

const props = defineProps({
  choices: { type: Array, required: true },
  tried: { type: Array, default: () => [] }, // positions already tried and wrong
  disabled: { type: Boolean, default: false },
})
const emit = defineEmits(['choose'])

function choose(i, event) {
  releaseFocusAfterPointer(event)
  if (!props.disabled && !props.tried.includes(i)) emit('choose', i)
}
</script>

<template>
  <div class="choices" role="group" :aria-label="t('pads.choose')">
    <button
      v-for="(choice, i) in choices"
      :key="choice"
      type="button"
      :class="{ tried: tried.includes(i) }"
      :disabled="disabled || tried.includes(i)"
      @click="choose(i, $event)"
    >
      {{ choice }}
    </button>
  </div>
</template>

<style scoped>
.choices {
  display: grid;
  gap: 0.6rem;
  max-inline-size: 22rem;
  margin-inline: auto;
}

.choices button {
  min-block-size: var(--key-size, 4rem);
  font-size: 1.6rem;
  font-weight: 600;
}

.choices button.tried {
  opacity: 0.4;
  text-decoration: line-through;
}
</style>
