<script setup>
// Shows the hint ladder one step at a time: nudge, picture, worked example.
import { ref, watch } from 'vue'
import { api } from '../lib/api.js'
import { visualFor } from '../lib/counting.js'
import { releaseFocusAfterPointer } from '../lib/focus.js'
import { t } from '../lib/i18n.js'
import { speak } from '../lib/speech.js'
import ProblemVisual from './ProblemVisual.vue'
import Icon from './Icon.vue'

const props = defineProps({
  problemId: { type: String, required: true },
  start: { type: String, default: 'nudge' },
  // The whole ladder, already here (home practice, offline): no need to ask the hub.
  given: { type: Array, default: null },
})

const hints = ref([])
const shown = ref(0)
const error = ref('')

async function load() {
  error.value = ''
  try {
    hints.value = props.given
      ? props.given.slice(Math.max(0, props.given.findIndex((h) => h.step === props.start)))
      : await api.hints(props.problemId, props.start)
    shown.value = 1
  } catch (e) {
    error.value = e.message
  }
}

watch(() => [props.problemId, props.start], load, { immediate: true })

// Read each hint aloud as it appears. A worked example is read step by step.
watch(shown, (n) => {
  const hint = hints.value[n - 1]
  if (!hint) return
  const parts = [hint.text]
  if (hint.example) parts.push(hint.example.question, ...hint.example.steps)
  speak(parts.join(' '))
})
</script>

<template>
  <section class="hints" :aria-label="t('hints.label')">
    <p v-if="error" role="alert">{{ error }}</p>
    <article v-for="hint in hints.slice(0, shown)" :key="hint.step" class="hint pop">
      <p class="hint-text"><Icon name="lightbulb" :size="22" /> {{ hint.text }}</p>
      <ProblemVisual v-if="hint.visual" :visual="hint.visual" :seed="problemId" />
      <div v-if="hint.example" class="example">
        <p class="example-question">{{ hint.example.question }}</p>
        <ProblemVisual
          v-if="visualFor(hint.example)"
          :visual="visualFor(hint.example)"
          :seed="`${problemId}-example`"
        />
        <ol>
          <li v-for="(step, i) in hint.example.steps" :key="i">{{ step }}</li>
        </ol>
      </div>
    </article>
    <button
      v-if="shown < hints.length"
      type="button"
      @click="shown++, releaseFocusAfterPointer($event)"
    >
      {{ t('hints.more') }}
    </button>
  </section>
</template>

<style scoped>
.hints {
  display: grid;
  gap: 0.8rem;
}

/* Help is calm paper, not the amber of "not quite yet": it isn't a correction. */
.hint {
  display: grid;
  gap: 12px;
  padding: 16px 20px;
  border: 1px solid var(--border);
  border-radius: 16px;
  background: var(--surface);
}

.hint-text {
  margin: 0;
  font-weight: 600;
}

.hint-text .icon {
  vertical-align: -4px;
  color: var(--muted);
}

.example {
  background: var(--bg);
  border-radius: 12px;
  padding: 12px 20px;
}

.example-question {
  margin: 0;
  font-size: 1.4rem;
  font-weight: 600;
}

.example ol {
  margin: 0.4rem 0 0;
  padding-inline-start: 1.4rem;
}
</style>
