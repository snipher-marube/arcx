<script setup>
// Choose who is learning, or add a new learner (nickname + animal picture).
// Nicknames only, never real names. See docs/CHILD_SAFETY.md.
import { computed, onMounted, ref, watch } from 'vue'
import { AVATARS, api, grownUps } from '../lib/api.js'
import { speechAvailable } from '../lib/speech.js'
import { t } from '../lib/i18n.js'
import PinPad from './PinPad.vue'
import UpdateNotice from './UpdateNotice.vue'

const emit = defineEmits(['chosen', 'check-level', 'class-progress', 'teach', 'timer'])

const allLearners = ref([])
// With more than one class, each device remembers the class it was last used for.
const CLASS_KEY = 'arcx-class'
const classes = ref([])
const classId = ref(Number(localStorage.getItem(CLASS_KEY)) || null)
const chosenClass = computed(() =>
  classes.value.length > 1 ? (classes.value.find((c) => c.id === classId.value) ?? null) : null,
)
const learners = computed(() =>
  chosenClass.value
    ? allLearners.value.filter((l) => l.class_id === chosenClass.value.id)
    : allLearners.value,
)
watch(classId, (id) => {
  localStorage.setItem(CLASS_KEY, String(id))
  adding.value = learners.value.length === 0
})
const loadError = ref('')
const adding = ref(false)
const nickname = ref('')
const avatar = ref('lion')
const formError = ref('')
const saving = ref(false)
// A newer version, if the installed app found one (see backend/services/updates.py).
const updateStatus = ref(null)
// True while the hub has a grown-ups PIN and this tab hasn't typed it yet.
const locked = ref(false)

async function loadHub() {
  try {
    const hub = await api.hubStatus()
    locked.value = Boolean(hub?.pin_required) && !grownUps.token
  } catch {
    locked.value = false // the server still refuses grown-up requests without the PIN
  }
}

// Never in the way: without an answer, nothing is shown.
async function loadUpdate() {
  try {
    const status = await api.updateStatus()
    updateStatus.value = status?.available ? status : null
  } catch {
    updateStatus.value = null
  }
}

const VOICE_COMMAND = 'sudo apt install speech-dispatcher-espeak-ng'
const describedBy = computed(() => (formError.value ? 'nickname-hint nickname-error' : 'nickname-hint'))

async function load() {
  loadError.value = ''
  try {
    const [list, found] = await Promise.all([api.listLearners(), api.classes()])
    allLearners.value = list
    classes.value = found ?? []
    if (classes.value.length > 1 && !chosenClass.value) classId.value = classes.value[0].id
    adding.value = learners.value.length === 0
  } catch (e) {
    loadError.value = e.message
  }
}

async function add(event) {
  formError.value = ''
  if (!event.target.checkValidity()) {
    formError.value = t('picker.nicknameRule')
    return
  }
  saving.value = true
  try {
    const learner = await api.createLearner(
      nickname.value.trim(),
      avatar.value,
      chosenClass.value?.id ?? null,
    )
    emit('chosen', learner)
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

onMounted(() => {
  load()
  loadUpdate()
  loadHub()
})
</script>

<template>
  <section class="picker">
    <p class="brand">
      <!-- Same drawing as docs/assets/logo.svg, in the theme's colours. -->
      <svg class="logo" viewBox="0 60 412 166" role="img" aria-label="ARCx">
        <g fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">
          <path
            d="M20 200v-80a40 40 0 0 1 80 0v80M140 200V80h25a35 35 0 0 1 0 70h-25M170 150l35 50M336.4 97.6A60 60 0 1 0 336.4 182.4"
            stroke-width="22"
          />
          <path d="M368 181l28 28M368 209l28-28" stroke-width="14" />
        </g>
        <circle cx="60" cy="152" r="14" class="dot" />
      </svg>
    </p>
    <h1>{{ t('picker.who') }}</h1>

    <div v-if="classes.length > 1" class="classes" role="group" :aria-label="t('picker.class')">
      <button
        v-for="c in classes"
        :key="c.id"
        type="button"
        :aria-pressed="c.id === classId ? 'true' : 'false'"
        @click="classId = c.id"
      >
        {{ c.name }}
      </button>
    </div>

    <p v-if="loadError" role="alert" class="error">
      {{ loadError }}
      <button type="button" @click="load">{{ t('app.tryAgain') }}</button>
    </p>

    <ul v-if="learners.length" class="learners">
      <li v-for="learner in learners" :key="learner.id">
        <button type="button" class="learner" @click="emit('chosen', learner)">
          <span class="avatar" aria-hidden="true">{{ AVATARS[learner.avatar] ?? '🙂' }}</span>
          {{ learner.nickname }}
        </button>
      </li>
    </ul>

    <button v-if="!adding && !loadError" type="button" class="primary" @click="adding = true">
      {{ t('picker.new') }}
    </button>

    <!-- Kept closed and out of the lesson, so children don't open it by accident.
         Shown with no learners too: a teacher may only ever use Teach the class. -->
    <details v-if="!loadError" class="grown-ups">
      <summary>
        {{ t('picker.grownUps')
        }}<span v-if="updateStatus" class="update-flag">{{ t('picker.updateFlag') }}</span>
      </summary>
      <PinPad v-if="locked" @unlocked="locked = false" />
      <template v-else>
        <UpdateNotice v-if="updateStatus" :status="updateStatus" />
        <!-- Read aloud hides itself without an on-device voice: say why, and how to fix it. -->
        <div v-if="!speechAvailable" class="no-voice">
          <p>
            <strong>{{ t('picker.noVoiceTitle') }}</strong> {{ t('picker.noVoice') }}
          </p>
          <p>
            {{ t('picker.noVoiceFix') }}
            <code>{{ VOICE_COMMAND }}</code>{{ t('picker.noVoiceThen') }} ARC<sub>x</sub>
            {{ t('picker.noVoiceMenu') }}
          </p>
        </div>
        <button type="button" class="primary" @click="emit('teach')">
          <span aria-hidden="true">🧑‍🏫</span> {{ t('picker.teach') }}
        </button>
        <button type="button" @click="emit('timer')">
          <span aria-hidden="true">⏱️</span> {{ t('picker.timer') }}
        </button>
        <template v-if="learners.length">
          <button type="button" class="primary" @click="emit('class-progress', chosenClass)">
            {{ t('picker.classProgress') }}
          </button>
          <p class="hint">
            {{ t('picker.checkLevelHint') }}
          </p>
          <ul>
            <li v-for="learner in learners" :key="learner.id">
              <span>
                <span aria-hidden="true">{{ AVATARS[learner.avatar] ?? '🙂' }}</span>
                {{ learner.nickname }}
              </span>
              <button type="button" @click="emit('check-level', learner)">
                {{ t('picker.checkLevel')
                }}<span class="visually-hidden">{{ t('picker.forLearner', { name: learner.nickname }) }}</span>
              </button>
            </li>
          </ul>
        </template>
      </template>
    </details>

    <form v-if="adding" class="new" novalidate @submit.prevent="add">
      <h2>{{ t('picker.makeCard') }}</h2>

      <div class="field">
        <label for="nickname">{{ t('picker.nickname') }}</label>
        <span id="nickname-hint" class="hint">{{ t('picker.nicknameHint') }}</span>
        <input
          id="nickname"
          v-model="nickname"
          name="nickname"
          required
          maxlength="20"
          :pattern="NICKNAME_PATTERN"
          autocomplete="off"
          :aria-describedby="describedBy"
          :aria-invalid="formError ? 'true' : 'false'"
        />
        <p v-if="formError" id="nickname-error" class="error">
          <span role="img" :aria-label="t('app.error')">⚠️</span> {{ formError }}
        </p>
      </div>

      <fieldset class="avatars">
        <legend>{{ t('picker.pickAnimal') }}</legend>
        <label v-for="(emoji, name) in AVATARS" :key="name" class="avatar-choice">
          <input v-model="avatar" type="radio" name="avatar" :value="name" />
          <span class="avatar" aria-hidden="true">{{ emoji }}</span>
          <span class="visually-hidden">{{ t(`avatars.${name}`) }}</span>
        </label>
      </fieldset>

      <button type="submit" class="primary" :disabled="saving">{{ t('picker.start') }}</button>
    </form>
  </section>
</template>

<style scoped>
.classes {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
}

.classes button[aria-pressed='true'] {
  border-color: var(--brand);
  background: var(--brand-soft);
  font-weight: 600;
}

.picker {
  display: grid;
  gap: 24px;
  justify-items: center;
  text-align: center;
}

.picker h1 {
  margin: 0;
}

/* The product name as its logo: the A is an arch, its crossbar one counter. */
.brand {
  margin: 0;
  color: var(--brand);
}

.logo {
  display: block;
  block-size: 36px;
  inline-size: 89px; /* 36px tall at the drawing's 412:166 ratio */
}

.logo .dot {
  fill: var(--accent);
}

.learners {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 16px;
  list-style: none;
  padding: 0;
  margin: 0;
}

.learner {
  display: grid;
  justify-items: center;
  gap: 8px;
  min-inline-size: 9.6rem;
  padding: 20px 16px 16px;
  border-radius: 16px;
  font-size: 1.2rem;
  font-weight: 600;
}

.avatar {
  font-size: 3.2rem;
  line-height: 1;
}

/* The avatars in the "make your card" form stay their own size. */
.avatars .avatar {
  font-size: 2.6rem;
}

.new {
  display: grid;
  gap: 1rem;
  inline-size: min(100%, 26rem);
  text-align: start;
  padding: 1.2rem;
  border-radius: 20px;
  background: var(--surface);
  border: 2px solid var(--border);
}

.new h2 {
  margin: 0;
  text-align: center;
}

.field {
  display: grid;
  gap: 0.4rem;
}

.field label {
  font-weight: 600;
}

.hint {
  color: var(--muted);
  font-size: 0.85rem;
}

.field input {
  padding: 0.4rem 0.8rem;
  border: 2px solid var(--border);
  border-radius: 12px;
  background: var(--bg);
}

.field input[aria-invalid='true'] {
  border-color: var(--try);
}

.error {
  margin: 0;
  color: var(--try);
  font-weight: 600;
}

/* Four across, so the eight animals sit in two even rows. */
.avatars {
  display: grid;
  grid-template-columns: repeat(4, 3.6rem);
  gap: 0.4rem;
  border: none;
  padding: 0;
  margin: 0;
}

.avatars legend {
  font-weight: 600;
  margin-block-end: 0.4rem;
}

.avatar-choice {
  position: relative;
  cursor: pointer;
}

.avatar-choice input {
  position: absolute;
  opacity: 0;
  inset: 0;
  margin: 0;
  cursor: pointer;
}

.grown-ups {
  inline-size: min(100%, 26rem);
  margin-block-start: 1.5rem;
  text-align: start;
  color: var(--muted);
}

.grown-ups summary {
  cursor: pointer;
  font-size: 0.85rem;
  text-align: center;
}

.no-voice {
  display: grid;
  gap: 0.4rem;
  margin-block: 0.8rem;
  padding: 0.8rem 1rem;
  border: 1px solid var(--border);
  border-radius: 16px;
  font-size: 0.9rem;
  color: var(--text);
}

.no-voice p {
  margin: 0;
}

.no-voice code {
  overflow-wrap: anywhere;
}

.update-flag {
  color: var(--brand);
}

.grown-ups ul {
  display: grid;
  gap: 0.4rem;
  list-style: none;
  padding: 0;
  margin: 0;
}

.grown-ups li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 0.6rem;
  color: var(--text);
}

/* The picture is the visible control. Sibling selectors work in every browser. */
.avatar-choice .avatar {
  display: grid;
  place-items: center;
  inline-size: 3.6rem;
  block-size: 3.6rem;
  border: 3px solid transparent;
  border-radius: 14px;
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
