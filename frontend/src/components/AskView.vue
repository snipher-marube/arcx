<script setup>
// "Ask a question": the child types a sum or a short story, and the helper explains
// it. The backend only lets through maths it checked in code; anything else gets a
// fixed, kind reply (see backend/prompts/). The lesson waits underneath.
import { nextTick, onMounted, ref } from 'vue'
import { api } from '../lib/api.js'
import { speak, stop } from '../lib/speech.js'

defineEmits(['back'])

const MAX_LENGTH = 500 // the backend's MAX_QUESTION_LENGTH
const EXAMPLES = ['7 + 5', '63 - 28', 'Juma had 12 sweets. He ate 5. How many are left?']

const question = ref('')
const asked = ref('') // the question the reply is for
const reply = ref('')
const error = ref('')
const busy = ref(false)
const box = ref(null)

function friendly(e) {
  if (e.status === 503) return "The helper isn't switched on. Ask your teacher to start it."
  if (e.status === 504) return 'The helper took too long. Please try again.'
  return e.message
}

async function ask() {
  const text = question.value.trim()
  if (!text || busy.value) return
  stop()
  busy.value = true
  error.value = ''
  reply.value = ''
  try {
    reply.value = (await api.ask(text)).reply
    asked.value = text
    question.value = ''
    speak(reply.value)
  } catch (e) {
    error.value = friendly(e)
  } finally {
    busy.value = false
    await nextTick()
    box.value?.focus()
  }
}

function useExample(sum) {
  question.value = sum
  box.value?.focus()
}

onMounted(() => box.value?.focus())
</script>

<template>
  <section class="ask">
    <header class="top">
      <h1><span aria-hidden="true">❓</span> Ask a question</h1>
      <button type="button" @click="stop(), $emit('back')">← Back to my lesson</button>
    </header>

    <form class="question" @submit.prevent="ask">
      <label for="ask-box">Type a sum or a short story, and I'll show you how to work it out.</label>
      <div class="row">
        <input
          id="ask-box"
          ref="box"
          v-model="question"
          type="text"
          autocomplete="off"
          enterkeyhint="send"
          placeholder="Like 7 + 5"
          :maxlength="MAX_LENGTH"
          aria-describedby="ask-note"
        />
        <button type="submit" class="primary" :disabled="busy || !question.trim()">Ask</button>
      </div>
      <p id="ask-note" class="note">Only numbers and maths here. Never type your name or where you live.</p>
      <p class="examples">
        <span>Try:</span>
        <button v-for="sum in EXAMPLES" :key="sum" type="button" class="quiet" @click="useExample(sum)">
          {{ sum }}
        </button>
      </p>
    </form>

    <div aria-live="polite">
      <p v-if="busy" class="thinking"><span aria-hidden="true">🤔</span> Thinking…</p>
      <p v-else-if="error" role="alert" class="error">{{ error }}</p>
      <article v-else-if="reply" class="reply pop">
        <p class="asked">{{ asked }}</p>
        <p class="text">{{ reply }}</p>
        <button type="button" class="quiet" @click="speak(reply, { force: true })">
          <span aria-hidden="true">🔊</span> Hear it again
        </button>
      </article>
    </div>
  </section>
</template>

<style scoped>
.top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 0.6rem;
}

.question label {
  display: block;
  font-size: 1.2rem;
  font-weight: 600;
  margin-block-end: 0.6rem;
}

.row {
  display: flex;
  gap: 0.5rem;
}

.row input {
  flex: 1;
  min-inline-size: 0;
  padding: 0.4rem 0.8rem;
  border: 2px solid var(--border);
  border-radius: 14px;
  background: var(--surface);
  font-size: 1.5rem;
}

.note {
  color: var(--muted);
  font-size: 0.95rem;
}

.examples {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem;
}

.examples button {
  border-color: var(--border); /* a sum to tap, not plain text */
  font-weight: 600;
}

.thinking {
  font-size: 1.25rem;
  font-weight: 600;
  color: var(--brand);
}

.reply {
  margin-block-start: 1rem;
  padding: 1rem 1.2rem;
  border: 2px solid var(--border);
  border-radius: 16px;
  background: var(--surface);
}

.asked {
  margin: 0;
  color: var(--muted);
  font-weight: 600;
}

.text {
  font-size: 1.25rem;
  white-space: pre-line;
}

.error {
  color: var(--try);
  font-weight: 600;
}
</style>
