<script setup>
// "My path": every skill as a stepping stone, grade by grade, so a child can see
// how far they've come and what's next. Same statuses as lessons and the class view.
import { computed, nextTick, onMounted, ref } from 'vue'
import { AVATARS, api } from '../lib/api.js'

const props = defineProps({
  learner: { type: Object, required: true },
})
const emit = defineEmits(['back'])

const path = ref(null)
const error = ref('')
const here = ref(null)

// A picture for each topic, for children who can't read the skill names yet.
const TOPICS = {
  'whole-numbers': '🔢',
  addition: '➕',
  subtraction: '➖',
  money: '🪙',
  time: '🕒',
  shapes: '🔺',
  fractions: '🍊',
  patterns: '🔁',
}

const grades = computed(() => {
  const out = new Map()
  for (const s of path.value?.skills ?? []) {
    if (!out.has(s.grade)) out.set(s.grade, [])
    out.get(s.grade).push(s)
  }
  return [...out].map(([grade, skills]) => ({ grade, skills }))
})
const learned = computed(() => path.value?.skills.filter((s) => s.status === 'mastered').length ?? 0)

function stone(s) {
  if (s.id === path.value.working_on) {
    return { mark: AVATARS[props.learner.avatar] ?? '🙂', words: 'learning now' }
  }
  if (s.status === 'mastered') return { mark: '⭐', words: 'learned' }
  if (s.status === 'practising') return { mark: '🌱', words: 'started' }
  return { mark: '', words: 'not yet' }
}

async function load() {
  error.value = ''
  try {
    path.value = await api.path(props.learner.public_id)
    await nextTick()
    here.value?.scrollIntoView?.({ block: 'center' })
  } catch (e) {
    error.value = e.message
  }
}

onMounted(load)
</script>

<template>
  <section class="skill-path">
    <header class="top">
      <h1>My path</h1>
      <button type="button" @click="emit('back')">← Back to my lesson</button>
    </header>

    <p v-if="error" role="alert" class="error">
      {{ error }}
      <button type="button" @click="load">Try again</button>
    </p>

    <template v-if="path">
      <p class="summary">
        <template v-if="learned">
          You have learned {{ learned }} {{ learned === 1 ? 'skill' : 'skills' }}! ⭐
        </template>
        <template v-else>Every star is a skill you have learned. Your first one is coming!</template>
      </p>

      <section v-for="g in grades" :key="g.grade" class="grade">
        <h2>Grade {{ g.grade }}</h2>
        <ol class="stones">
          <li
            v-for="s in g.skills"
            :key="s.id"
            :ref="(el) => s.id === path.working_on && (here = el)"
            class="stone"
            :class="[s.status, { here: s.id === path.working_on }]"
          >
            <span class="mark" aria-hidden="true">{{ stone(s).mark }}</span>
            <span class="name">
              <span class="topic" aria-hidden="true">{{ TOPICS[s.substrand] ?? '' }}</span>
              {{ s.name }}
              <span class="visually-hidden">: {{ stone(s).words }}</span>
              <span v-if="s.id === path.working_on" class="you pop">You are here</span>
            </span>
          </li>
        </ol>
      </section>

      <p v-if="!path.working_on" class="summary">🎉 You have learned every skill!</p>
    </template>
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

.summary {
  font-size: 1.25rem;
  font-weight: 600;
}

.grade h2 {
  margin-block: 1.6rem 0.6rem;
}

/* Stones joined by a line, like a path across the page. */
.stones {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 0.5rem;
  position: relative;
}

.stones::before {
  content: '';
  position: absolute;
  inset-block: 1rem;
  inset-inline-start: 1.25rem;
  border-inline-start: 3px dashed var(--border);
}

.stone {
  position: relative;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  min-block-size: var(--target-size);
  padding-inline-end: 0.75rem;
  border-radius: 1.5rem;
}

.mark {
  display: grid;
  place-items: center;
  flex: none;
  inline-size: 2.5rem;
  block-size: 2.5rem;
  border-radius: 50%;
  background: var(--surface);
  border: 3px solid var(--border);
  font-size: 1.25rem;
}

.mastered .mark {
  border-color: var(--good);
  background: var(--good-soft);
}

.practising .mark {
  border-color: var(--brand);
}

.not-started .name {
  color: var(--muted);
}

.here {
  background: var(--brand-soft);
  font-weight: 600;
}

.here .name {
  color: var(--text);
}

.here .mark {
  border-color: var(--brand);
  inline-size: 3rem;
  block-size: 3rem;
  margin-inline-start: -0.25rem;
  font-size: 1.6rem;
}

.name {
  flex: 1;
  min-inline-size: 0;
  padding-block: 0.25rem;
}

.topic {
  margin-inline-end: 0.25rem;
}

.you {
  display: block;
  inline-size: fit-content;
  margin-block-start: 0.25rem;
  padding: 0.15rem 0.6rem;
  border-radius: 1rem;
  background: var(--brand);
  color: var(--brand-text);
  font-size: 0.9rem;
}

.error {
  color: var(--try);
  font-weight: 600;
}
</style>
