<script setup>
// Choose who is learning, or add a new learner (nickname + animal picture).
// Nicknames only, never real names. See docs/CHILD_SAFETY.md.
import { computed, onMounted, ref, watch } from 'vue'
import { AVATARS, api } from '../lib/api.js'
import Logo from './Logo.vue'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'

const emit = defineEmits(['chosen', 'grown-ups'])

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
  clearSearch()
})

// Finding your card in a big class: tap the first letter of your name (easy for a
// six-year-old), or type it (easier for a teacher). Only shown when there are more
// cards than fit at a glance.
const SEARCH_FROM = 7
const query = ref('')
const letter = ref('')
// Lower case without accents, so "zawadi" finds "Zawadi" and "e" finds "É".
const plain = (text) => text.normalize('NFD').replace(/\p{M}/gu, '').toLocaleLowerCase()
const letters = computed(() =>
  [...new Set(learners.value.map((l) => plain(l.nickname).charAt(0).toLocaleUpperCase()))].sort(),
)
const shown = computed(() => {
  if (letter.value) {
    return learners.value.filter((l) => plain(l.nickname).startsWith(plain(letter.value)))
  }
  const q = plain(query.value.trim())
  return q ? learners.value.filter((l) => plain(l.nickname).includes(q)) : learners.value
})

function chooseLetter(l) {
  query.value = ''
  letter.value = letter.value === l ? '' : l
}

function clearSearch() {
  query.value = ''
  letter.value = ''
}

// Enter with one name left opens it, so a teacher can type a name and press Enter.
function searchEnter() {
  if (shown.value.length === 1) emit('chosen', shown.value[0])
}
const loadError = ref('')
const adding = ref(false)
const nickname = ref('')
const avatar = ref('lion')
const formError = ref('')
const saving = ref(false)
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

onMounted(load)
</script>

<template>
  <section class="picker">
    <p class="brand">
      <Logo />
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

    <div v-if="learners.length >= SEARCH_FROM" class="find">
      <label class="search">
        <Icon name="search" :size="22" />
        <span class="visually-hidden">{{ t('picker.find') }}</span>
        <input
          v-model="query"
          type="search"
          autocomplete="off"
          enterkeyhint="go"
          :placeholder="t('picker.find')"
          @input="letter = ''"
          @keydown.enter.prevent="searchEnter"
          @keydown.esc="clearSearch"
        />
      </label>
      <div class="letters" role="group" :aria-label="t('picker.letters')">
        <button
          type="button"
          :aria-pressed="!letter && !query ? 'true' : 'false'"
          @click="clearSearch"
        >
          {{ t('picker.all') }}
        </button>
        <button
          v-for="l in letters"
          :key="l"
          type="button"
          :aria-pressed="letter === l ? 'true' : 'false'"
          :aria-label="t('picker.startsWith', { letter: l })"
          @click="chooseLetter(l)"
        >
          {{ l }}
        </button>
      </div>
    </div>

    <p v-if="learners.length && !shown.length" class="no-match" role="status">
      {{ t('picker.noMatch') }}
    </p>

    <ul v-if="shown.length" class="learners">
      <li v-for="learner in shown" :key="learner.id">
        <button type="button" class="learner" @click="emit('chosen', learner)">
          <span class="avatar" aria-hidden="true">{{ AVATARS[learner.avatar] ?? '🙂' }}</span>
          {{ learner.nickname }}
        </button>
      </li>
    </ul>

    <button v-if="!adding && !loadError" type="button" class="primary" @click="adding = true">
      {{ t('picker.new') }}
    </button>

    <!-- Grown-ups sign in on their own page (GrownUpsSignIn.vue), never here. -->
    <button v-if="!loadError" type="button" class="grown-ups" @click="emit('grown-ups')">
      <Icon name="chevron-right" /> {{ t('picker.grownUps') }}
    </button>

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
          <Icon name="warning" /><span class="visually-hidden">{{ t('app.error') }}</span> {{ formError }}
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

/* The product name as its logo. */
.brand {
  margin: 0;
  color: var(--brand);
  font-size: 36px;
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

/* Quiet and out of the children's way. */
.grown-ups {
  min-block-size: 40px;
  border: 0;
  background: none;
  color: var(--muted);
  font-size: 0.8rem;
}

.grown-ups:hover {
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
/* Finding a card: a search box, and big first-letter buttons for children. */
.find {
  display: grid;
  justify-items: center;
  gap: 12px;
  inline-size: 100%;
}

.search {
  display: flex;
  align-items: center;
  gap: 8px;
  inline-size: min(100%, 24rem);
  min-block-size: var(--target-size);
  padding-inline: 16px;
  border: 2px solid var(--border);
  border-radius: 14px;
  background: var(--surface);
  color: var(--muted);
}

.search:focus-within {
  outline: 4px solid var(--focus);
  outline-offset: 3px;
}

.search input {
  flex: 1;
  min-inline-size: 0;
  border: 0;
  outline: none;
  background: transparent;
  color: var(--text);
}

.letters {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px;
}

.letters button {
  min-inline-size: var(--target-size);
  padding-inline: 12px;
  font-weight: 600;
}

.letters button[aria-pressed='true'] {
  border-color: var(--brand);
  background: var(--brand-soft);
}

.no-match {
  margin: 0;
  color: var(--muted);
  font-weight: 600;
}

/* Laptops: the cards spread wider than the reading column, so a class fits on one
   screen without scrolling. */
@media (min-width: 900px) and (orientation: landscape) {
  .picker {
    gap: 16px;
  }
  .learners {
    --wide: min(100vw - 4rem, 68rem);
    justify-self: start;
    inline-size: var(--wide);
    margin-inline: calc((100% - var(--wide)) / 2);
  }
  .learner {
    min-inline-size: 8rem;
    padding: 10px 12px;
    gap: 4px;
  }
  .learner .avatar {
    font-size: 2.4rem;
  }
  /* The search box and the letters share one row. */
  .find {
    display: flex;
    flex-wrap: wrap;
    justify-content: center;
    align-items: center;
    gap: 12px 16px;
  }
  .search {
    inline-size: 18rem;
  }
}
</style>
