<script setup>
// The grown-ups' home, once signed in (GrownUpsSignIn.vue): each PIN sees only its own
// part (backend/services/hub_pin.py). Teachers teach; whoever runs the hub looks
// after it. With one PIN, both show.
import { computed, onMounted, ref, watch } from 'vue'
import { AVATARS, PICTURES, api, grownUps } from '../lib/api.js'
import { speechAvailable } from '../lib/speech.js'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'
import NewLearner from './NewLearner.vue'
import UpdateNotice from './UpdateNotice.vue'

const emit = defineEmits(['check-level', 'plan', 'class-progress', 'report', 'usage', 'packs', 'health', 'teach', 'timer'])

// The class this device was last used for, as on the card screen (LearnerPicker.vue).
const allLearners = ref([])
const classes = ref([])
// The class this device shows on the card screen, set here by the teacher.
const classId = ref(Number(localStorage.getItem('arcx-class')) || null)
const chosenClass = computed(() =>
  classes.value.length > 1 ? (classes.value.find((c) => c.id === classId.value) ?? classes.value[0]) : null,
)
watch(classId, (id) => localStorage.setItem('arcx-class', String(id)))
const learners = computed(() =>
  chosenClass.value
    ? allLearners.value.filter((l) => l.class_id === chosenClass.value.id)
    : allLearners.value,
)

// A newer version, if the installed app found one (see backend/services/updates.py).
const updateStatus = ref(null)

// The AI helper (Ollama) behind "Ask a question".
const ai = ref(null) // { status: 'on' | 'no-model' | 'off', model }
const aiLoading = ref(false)
const aiState = computed(() =>
  aiLoading.value || !ai.value ? 'checking' : ai.value.status === 'no-model' ? 'noModel' : ai.value.status,
)

async function loadAi() {
  aiLoading.value = true
  try {
    ai.value = await api.aiStatus()
  } catch {
    ai.value = { status: 'off', model: '' } // can't ask the hub: the helper can't answer either
  } finally {
    aiLoading.value = false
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

const print = () => window.print()

// "Let tablets and phones connect": hub mode from the next start (services/hub_network.py).
const network = ref(null) // { on, saved, addresses }
const networkError = ref('')
async function loadNetwork() {
  try {
    network.value = await api.network()
  } catch {
    network.value = null // an older hub: no switch
  }
}
async function setNetwork(on) {
  networkError.value = ''
  try {
    network.value = await api.setNetwork(on)
  } catch (e) {
    networkError.value = e.message
  }
}

const START_AI_COMMAND = 'sudo systemctl start ollama'
const VOICE_COMMAND = 'sudo apt install speech-dispatcher-espeak-ng'

// Learners' secret pictures, shown only here (the card screen never gets them).
const made = ref(null) // the card just made, with its pictures
const pictureError = ref('')
const pictureNames = (learner) =>
  t('learners.picturesFor', { name: learner.nickname }) +
  ': ' +
  (learner.pictures ?? []).map((p) => t(`pictures.names.${p}`)).join(', ')

function created(learner) {
  made.value = learner
  allLearners.value = [...allLearners.value, learner]
}

async function newPictures(learner) {
  pictureError.value = ''
  try {
    const updated = await api.newPictures(learner.public_id)
    allLearners.value = allLearners.value.map((l) => (l.id === updated.id ? updated : l))
  } catch (e) {
    pictureError.value = e.message
  }
}

onMounted(async () => {
  if (grownUps.can('hub')) {
    loadAi()
    loadUpdate()
    loadNetwork()
  }
  try {
    const [list, found] = await Promise.all([api.listLearners(), api.classes()])
    allLearners.value = list
    classes.value = found ?? []
  } catch {
    // Never in the way: the tiles that need learners stay hidden.
  }
})
</script>

<template>
  <section class="home">
    <h1 v-if="grownUps.who()">{{ t('frame.home', { role: t(`roles.${grownUps.who()}`) }) }}</h1>
  <div class="panel">
      <UpdateNotice v-if="updateStatus && grownUps.can('hub')" :status="updateStatus" />

      <!-- Each PIN opens only its own part (services/hub_pin.py): teachers teach,
           whoever runs the hub looks after it. With one PIN, both show. -->
      <section v-if="grownUps.can('teacher')">
        <h2>{{ t('picker.teaching') }}</h2>
        <div class="tiles">
          <button
            v-if="learners.length"
            type="button"
            class="tile"
            @click="emit('plan', chosenClass)"
          >
            <Icon name="calendar" :size="22" /> {{ t('picker.plan') }}
          </button>
          <button
            v-if="learners.length"
            type="button"
            class="tile"
            @click="emit('class-progress', chosenClass)"
          >
            <Icon name="users" :size="22" /> {{ t('picker.classProgress') }}
          </button>
          <button
            v-if="learners.length"
            type="button"
            class="tile"
            @click="emit('report', chosenClass)"
          >
            <Icon name="clipboard-list" :size="22" /> {{ t('report.nav') }}
          </button>
          <button type="button" class="tile" @click="emit('teach')">
            <Icon name="presentation" :size="22" /> {{ t('picker.teach') }}
          </button>
          <button type="button" class="tile" @click="emit('timer')">
            <Icon name="timer" :size="22" /> {{ t('picker.timer') }}
          </button>
        </div>
      </section>

      <section v-if="grownUps.can('hub')">
        <h2>{{ t('picker.runningHub') }}</h2>
        <div class="tiles">
          <button v-if="learners.length" type="button" class="tile" @click="emit('usage')">
            <Icon name="bar-chart" :size="22" /> {{ t('usage.title') }}
          </button>
          <button type="button" class="tile" @click="emit('packs')">
            <Icon name="package" :size="22" /> {{ t('packs.title') }}
          </button>
          <button type="button" class="tile" @click="emit('health')">
            <Icon name="activity" :size="22" /> {{ t('health.title') }}
          </button>
        </div>
      </section>

      <section v-if="grownUps.can('hub')">
        <h2>{{ t('picker.thisComputer') }}</h2>
        <dl class="status">
          <div class="row">
            <dt>{{ t('picker.ai.label') }}</dt>
            <dd :class="['state', aiState]" aria-live="polite">
              <span class="dot" aria-hidden="true"></span>{{ t(`picker.ai.${aiState}`) }}
            </dd>
            <dd class="note">
              {{ t('picker.ai.whatFor') }}
              <template v-if="ai?.status === 'off'">
                {{ t('picker.ai.offFix') }} <code>{{ START_AI_COMMAND }}</code>{{ t('picker.ai.offThen') }}
              </template>
              <template v-else-if="ai?.status === 'no-model'">
                {{ t('picker.ai.noModelFix', { model: ai.model }) }}
              </template>
            </dd>
            <dd v-if="ai && ai.status !== 'on'">
              <button type="button" :disabled="aiState === 'checking'" @click="loadAi">
                {{ t('picker.ai.checkAgain') }}
              </button>
            </dd>
          </div>
          <!-- Read aloud hides itself without an on-device voice: say why, and how to fix it. -->
          <div class="row">
            <dt>{{ t('app.readAloud') }}</dt>
            <dd :class="['state', speechAvailable ? 'on' : 'off']">
              <span class="dot" aria-hidden="true"></span>{{ t(speechAvailable ? 'picker.ai.on' : 'picker.ai.off') }}
            </dd>
            <dd v-if="!speechAvailable" class="note no-voice">
              {{ t('picker.noVoice') }}
              {{ t('picker.noVoiceFix') }}
              <code>{{ VOICE_COMMAND }}</code>{{ t('picker.noVoiceThen') }} ARC<sub>x</sub>
              {{ t('picker.noVoiceMenu') }}
            </dd>
          </div>
          <div v-if="network" class="row">
            <dt>{{ t('network.label') }}</dt>
            <dd :class="['state', { on: network.on }]">
              <span class="dot" aria-hidden="true"></span>{{ t(network.on ? 'network.on' : 'network.off') }}
            </dd>
            <dd class="note">
              <template v-if="network.on">
                {{ t('network.open') }}
                <code v-for="a in network.addresses" :key="a" class="address">{{ a }}</code>
              </template>
              <template v-else>{{ t('network.what') }}</template>
              <strong v-if="network.saved !== network.on" class="restart">
                {{ t(network.saved ? 'network.restartOn' : 'network.restartOff') }}
              </strong>
            </dd>
            <dd>
              <label class="switch">
                <input type="checkbox" :checked="network.saved" @change="setNetwork($event.target.checked)" />
                {{ t('network.switch') }}
              </label>
            </dd>
            <dd v-if="networkError" role="alert" class="note">{{ networkError }}</dd>
          </div>
        </dl>
      </section>

      <section v-if="grownUps.can('teacher')" class="cards">
        <h2>{{ t('learners.title') }}</h2>
        <label v-if="classes.length > 1" class="device-class">
          {{ t('learners.deviceClass') }}
          <select :value="chosenClass?.id" @change="classId = Number($event.target.value)">
            <option v-for="c in classes" :key="c.id" :value="c.id">{{ c.name }}</option>
          </select>
        </label>
        <p class="note">{{ t('learners.note') }} {{ t('picker.checkLevelHint') }}</p>
        <p v-if="made" class="made" role="status">
          {{ t('learners.made', { name: made.nickname }) }}
          <span class="secret" :aria-label="pictureNames(made)">
            <span v-for="(p, i) in made.pictures" :key="i" aria-hidden="true">{{ PICTURES[p] }}</span>
          </span>
        </p>
        <p v-if="pictureError" role="alert" class="error">{{ pictureError }}</p>
        <ul v-if="learners.length" class="levels">
          <li v-for="learner in learners" :key="learner.id">
            <span>
              <span aria-hidden="true">{{ AVATARS[learner.avatar] ?? '🙂' }}</span>
              {{ learner.nickname }}
            </span>
            <span class="secret" :aria-label="pictureNames(learner)">
              <span v-for="(p, i) in learner.pictures ?? []" :key="i" aria-hidden="true">{{
                PICTURES[p]
              }}</span>
            </span>
            <span class="row-actions">
              <button type="button" @click="newPictures(learner)">
                {{ t('learners.newPictures')
                }}<span class="visually-hidden">{{ t('picker.forLearner', { name: learner.nickname }) }}</span>
              </button>
              <button type="button" @click="emit('check-level', learner)">
                {{ t('picker.checkLevel')
                }}<span class="visually-hidden">{{ t('picker.forLearner', { name: learner.nickname }) }}</span>
              </button>
            </span>
          </li>
        </ul>
        <button v-if="learners.length" type="button" class="print" @click="print()">
          <Icon name="printer" /> {{ t('learners.print') }}
        </button>
        <NewLearner :class-id="chosenClass?.id ?? null" @created="created" />
      </section>
    </div>
  </section>
</template>

<style scoped>
.home {
  display: grid;
  gap: 16px;
}

.home h1 {
  margin: 0;
}

.panel {
  display: grid;
  gap: 24px;
  margin-block-start: 8px;
  padding: 20px;
  border: 1px solid var(--hairline);
  border-radius: 14px;
  background: var(--surface);
  color: var(--text);
}

.panel section {
  display: grid;
  gap: 10px;
}

.panel h2 {
  margin: 0;
  color: var(--text-2);
  font-size: 13px;
  font-weight: 500;
}

.panel .note {
  margin: 0;
  color: var(--muted);
  font-size: 13px;
}

.panel code {
  overflow-wrap: anywhere;
  font-size: 12px;
}

.tiles {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(9rem, 1fr));
  gap: 8px;
}

.tile {
  flex-direction: column;
  gap: 6px;
  min-block-size: 76px;
  padding: 12px;
  text-align: center;
}

.status {
  display: grid;
  margin: 0;
}

.row {
  display: grid;
  grid-template-columns: 7rem 1fr;
  align-items: center;
  gap: 4px 12px;
  padding-block: 10px;
  border-block-start: 1px solid var(--hairline);
}

.row dd {
  margin: 0;
}

/* The note and the button sit under the state, beside nothing. */
.row dd:not(.state) {
  grid-column: 2;
}

.row dd button {
  min-block-size: 32px;
}

/* "This computer only" isn't a problem: a calm dot, not the amber of "off". */
.address,
.restart {
  display: block;
  margin-block-start: 4px;
}

.switch {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  min-block-size: 44px;
  cursor: pointer;
}

.switch input {
  inline-size: 20px;
  block-size: 20px;
}

.state {
  display: flex;
  align-items: center;
  gap: 8px;
  font-weight: 500;
}

.dot {
  inline-size: 8px;
  block-size: 8px;
  border-radius: 50%;
  background: var(--muted);
}

.state.on .dot {
  background: var(--good);
}

.state.off .dot,
.state.noModel .dot {
  background: var(--try);
}

.levels {
  display: grid;
  max-block-size: 240px;
  overflow-y: auto;
  margin: 0;
  padding: 0;
  list-style: none;
  border-block-start: 1px solid var(--hairline);
}

.levels li {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 6px 4px;
  border-block-end: 1px solid var(--hairline);
}

.levels button {
  min-block-size: 32px;
}

.device-class {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.secret {
  font-size: 1.4rem;
  letter-spacing: 0.2em;
}

.row-actions {
  display: flex;
  gap: 6px;
}

.made {
  margin: 0;
  padding: 10px 12px;
  border-radius: 10px;
  background: var(--brand-soft);
}

.error {
  margin: 0;
  color: var(--try);
  font-weight: 600;
}

/* Printed: only the learners' cards, to cut out and give each child theirs. */
@media print {
  .panel > section:not(.cards),
  .home > h1,
  .cards > .note,
  .cards button,
  .cards .new,
  .made {
    display: none;
  }
  .levels {
    max-block-size: none;
    overflow: visible;
  }
  .levels li {
    break-inside: avoid;
    padding-block: 12px;
  }
}
</style>
