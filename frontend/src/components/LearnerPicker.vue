<script setup>
// Choose who is learning: tap your card, then your 3 secret pictures. A grown-up makes
// the cards (NewLearner.vue). Nicknames only, never real names. See docs/CHILD_SAFETY.md.
import { computed, onMounted, ref } from 'vue'
import { AVATARS, api } from '../lib/api.js'
import { homePractice } from '../lib/homePractice.js'
import Logo from './Logo.vue'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'
import LearnerPictures from './LearnerPictures.vue'

const emit = defineEmits(['chosen', 'grown-ups', 'home'])

// Practice taken home on this phone, offered only away from the hub: on a shared school
// tablet, other children would otherwise open it with no sign-in.
const home = homePractice.get()
const offline = ref(false)

// Only this device's class, which a teacher sets on their home page (GrownUpsHome.vue):
// children can't switch to another class's cards.
const CLASS_KEY = 'arcx-class'
const learners = ref([])
const className = ref('') // shown with more than one class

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
const loaded = ref(false)
// The card tapped: its learner signs in with their pictures before anything opens.
const signingIn = ref(null)
async function load() {
  loadError.value = ''
  offline.value = false
  try {
    const classes = (await api.classes()) ?? []
    const saved = Number(localStorage.getItem(CLASS_KEY))
    const chosen = classes.length > 1 ? (classes.find((c) => c.id === saved) ?? classes[0]) : null
    className.value = chosen?.name ?? ''
    learners.value = await api.listLearners(chosen?.id)
    loaded.value = true
  } catch (e) {
    loadError.value = e.message
    offline.value = e.status === 0
  }
}

onMounted(load)
</script>

<template>
  <!-- After tapping a card: that learner's secret pictures (LearnerPictures.vue). -->
  <LearnerPictures
    v-if="signingIn"
    :learner="signingIn"
    @signed-in="emit('chosen', signingIn)"
    @back="signingIn = null"
  />
  <section v-else class="picker">
    <p class="brand">
      <Logo />
    </p>
    <h1>{{ t('picker.who') }}</h1>

    <p v-if="className" class="class-name">{{ className }}</p>

    <button v-if="home && offline" type="button" class="primary" @click="emit('home')">
      🏠 {{ t('home.open', { name: home.learner.nickname }) }}
    </button>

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
        <button type="button" class="learner" @click="signingIn = learner">
          <span class="avatar" aria-hidden="true">{{ AVATARS[learner.avatar] ?? '🙂' }}</span>
          {{ learner.nickname }}
        </button>
      </li>
    </ul>

    <p v-if="!loadError && loaded && !learners.length" class="note">{{ t('picker.noCards') }}</p>

    <!-- Grown-ups sign in on their own page (GrownUpsSignIn.vue), never here. -->
    <button v-if="!loadError" type="button" class="grown-ups" @click="emit('grown-ups')">
      <Icon name="chevron-right" /> {{ t('picker.grownUps') }}
    </button>

  </section>
</template>

<style scoped>
.class-name {
  margin: -16px 0 0;
  color: var(--muted);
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
