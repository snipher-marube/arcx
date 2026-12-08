<script setup>
// Station timer: groups take turns on the one device (or at a station) while the
// others work on slates or with objects. A big countdown per turn; when it ends, the
// next group's turn starts and is said aloud. Nothing is saved.
import { computed, onUnmounted, ref } from 'vue'
import { t } from '../lib/i18n.js'
import { speak } from '../lib/speech.js'

const emit = defineEmits(['back'])

const groups = ref(4)
const names = ref([]) // what the teacher typed for each group; blank means "Group N"
const minutes = ref(10)
const turn = ref(null) // index of the group whose turn it is; null before Start
const left = ref(0) // milliseconds left in this turn
const paused = ref(false)
let endAt = 0
let ticker = null

const clock = computed(() => {
  const seconds = Math.ceil(left.value / 1000)
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`
})
const name = (i) => names.value[i]?.trim() || t('timer.group', { n: i + 1 })

// Counted from the clock, not by adding up ticks, so a busy laptop doesn't drift.
function run(ms) {
  left.value = ms
  endAt = Date.now() + ms
  paused.value = false
  ticker ??= setInterval(tick, 250)
}

function tick() {
  left.value = Math.max(0, endAt - Date.now())
  if (left.value === 0) nextGroup()
}

function halt() {
  clearInterval(ticker)
  ticker = null
}

function start() {
  turn.value = 0
  speak(t('timer.yourTurnSpoken', { name: name(0) }), { force: true })
  run(minutes.value * 60_000)
}

function nextGroup() {
  turn.value = (turn.value + 1) % groups.value
  speak(t('timer.timesUp', { name: name(turn.value) }), { force: true })
  run(minutes.value * 60_000)
}

function pause() {
  halt()
  paused.value = true
}

function stop() {
  halt()
  turn.value = null
  paused.value = false
}

onUnmounted(halt)
</script>

<template>
  <section class="timer">
    <header class="top">
      <h1>{{ t('timer.title') }}</h1>
      <button type="button" @click="emit('back')">{{ t('app.back') }}</button>
    </header>

    <form v-if="turn === null" class="setup" @submit.prevent="start">
      <p class="hint">
        {{ t('timer.hint') }}
      </p>
      <label>
        {{ t('timer.groups') }}
        <select v-model.number="groups">
          <option v-for="n in [2, 3, 4, 5, 6]" :key="n" :value="n">{{ n }}</option>
        </select>
      </label>
      <fieldset class="names">
        <legend>{{ t('timer.names') }}</legend>
        <input
          v-for="i in groups"
          :key="i"
          v-model="names[i - 1]"
          type="text"
          maxlength="20"
          :placeholder="t('timer.group', { n: i })"
          :aria-label="t('timer.nameOf', { n: i })"
        />
      </fieldset>
      <label>
        {{ t('timer.minutes') }}
        <select v-model.number="minutes">
          <option v-for="n in [3, 5, 10, 15, 20]" :key="n" :value="n">{{ n }}</option>
        </select>
      </label>
      <button type="submit" class="primary">{{ t('timer.start') }}</button>
    </form>

    <template v-else>
      <div class="now">
        <p class="who" aria-live="assertive">{{ t('timer.yourTurn', { name: name(turn) }) }}</p>
        <p class="clock" :class="{ paused }" role="timer">{{ clock }}</p>
        <p class="next">{{ t('timer.next', { name: name((turn + 1) % groups) }) }}</p>
      </div>
      <div class="actions">
        <button v-if="paused" type="button" class="primary" @click="run(left)">{{ t('timer.carryOn') }}</button>
        <button v-else type="button" @click="pause">{{ t('timer.pause') }}</button>
        <button type="button" @click="nextGroup">{{ t('timer.nextGroup') }}</button>
        <button type="button" @click="stop">{{ t('timer.stop') }}</button>
      </div>
    </template>
  </section>
</template>

<style scoped>
.timer {
  display: grid;
  gap: 1.2rem;
}

.top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.6rem;
}

.top h1 {
  margin: 0 auto 0 0;
  font-size: 1.4rem;
}

.hint {
  color: var(--muted);
  margin: 0;
}

.setup {
  display: grid;
  justify-items: start;
  gap: 0.8rem;
}

.setup label {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  font-weight: 600;
}

.setup select {
  font: inherit;
  color: inherit;
  min-block-size: var(--target-size);
  padding: 0 0.6rem;
  border: 2px solid var(--border);
  border-radius: 14px;
  background: var(--surface);
}

.names {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin: 0;
  padding: 0;
  border: 0;
}

.names legend {
  margin-block-end: 0.4rem;
  font-weight: 600;
}

.names input {
  inline-size: 10rem;
  padding: 0 0.6rem;
  border: 2px solid var(--border);
  border-radius: 14px;
  background: var(--surface);
}

.now {
  text-align: center;
}

.now p {
  margin: 0;
}

/* Big enough to read from across a classroom. */
.who {
  font-size: clamp(1.8rem, 5vw, 3.4rem);
  font-weight: 600;
}

.clock {
  font-size: clamp(4rem, 18vw, 11rem);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  line-height: 1.1;
}

.clock.paused {
  color: var(--muted);
}

.next {
  color: var(--muted);
  font-size: clamp(1.2rem, 3vw, 1.8rem);
}

.actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.6rem;
}
</style>
