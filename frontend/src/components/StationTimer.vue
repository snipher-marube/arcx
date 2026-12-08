<script setup>
// Station timer: groups take turns on the one device (or at a station) while the
// others work on slates or with objects. A big countdown per turn; when it ends, the
// next group's turn starts and is said aloud. Nothing is saved.
import { computed, onUnmounted, ref } from 'vue'
import { t } from '../lib/i18n.js'
import { speak } from '../lib/speech.js'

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
    <header>
      <h1>{{ t('timer.title') }}</h1>
      <p class="sub">{{ t('timer.hint') }}</p>
    </header>

    <form v-if="turn === null" class="panel setup" @submit.prevent="start">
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
      <div class="panel now">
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
  gap: 24px;
}

h1 {
  margin: 0;
  font-size: 28px;
  font-weight: 500;
  line-height: 1.15;
}

.sub {
  max-inline-size: 64ch;
  margin: 4px 0 0;
  color: var(--muted);
  font-size: 14px;
}

.panel {
  padding: 20px;
  border: 1px solid var(--hairline);
  border-radius: 14px;
  background: var(--surface);
}

.setup {
  display: grid;
  justify-items: start;
  gap: 20px;
  max-inline-size: 720px;
}

.setup label {
  display: flex;
  align-items: center;
  gap: 12px;
  font-weight: 500;
}

.names {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 0;
  padding: 0;
  border: 0;
}

.names legend {
  margin-block-end: 8px;
  font-weight: 500;
}

.names input {
  inline-size: 160px;
}

/* The turn: big enough to read from across a classroom. */
.now {
  display: grid;
  gap: 8px;
  padding-block: 24px;
  text-align: center;
}

.now p {
  margin: 0;
}

.who {
  font-size: clamp(32px, 4.5vw, 56px);
  font-weight: 500;
}

.clock {
  font-size: clamp(80px, min(16vw, 26vh), 200px);
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  line-height: 1;
}

.clock.paused {
  color: var(--muted);
}

.next {
  color: var(--muted);
  font-size: clamp(20px, 2.5vw, 28px);
}

.actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
}
</style>
