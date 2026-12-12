<script setup>
// The grown-ups' home, once signed in (GrownUpsSignIn.vue): each PIN sees only its own
// part (backend/services/hub_pin.py). Teachers teach; whoever runs the hub looks
// after it. With one PIN, both show.
import { computed, onMounted, ref } from 'vue'
import { AVATARS, api, grownUps } from '../lib/api.js'
import { speechAvailable } from '../lib/speech.js'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'
import UpdateNotice from './UpdateNotice.vue'

const emit = defineEmits(['check-level', 'plan', 'class-progress', 'report', 'usage', 'packs', 'health', 'teach', 'timer'])

// The class this device was last used for, as on the card screen (LearnerPicker.vue).
const allLearners = ref([])
const classes = ref([])
const classId = Number(localStorage.getItem('arcx-class')) || null
const chosenClass = computed(() =>
  classes.value.length > 1 ? (classes.value.find((c) => c.id === classId) ?? classes.value[0]) : null,
)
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

const START_AI_COMMAND = 'sudo systemctl start ollama'
const VOICE_COMMAND = 'sudo apt install speech-dispatcher-espeak-ng'

onMounted(async () => {
  if (grownUps.can('hub')) {
    loadAi()
    loadUpdate()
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
        </dl>
      </section>

      <section v-if="learners.length && grownUps.can('teacher')">
        <h2>{{ t('picker.levels') }}</h2>
        <p class="note">{{ t('picker.checkLevelHint') }}</p>
        <ul class="levels">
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
</style>
