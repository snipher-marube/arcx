<script setup>
// A short hello at the start of each session (not the first: the placement check says hello
// then). The child's stars, what comes first and today's skill, read aloud, then one tap.
// The warm-up is the lesson's own quick review, when one is due, so it counts as usual.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { AVATARS, api } from '../lib/api.js'
import { releaseFocusAfterPointer } from '../lib/focus.js'
import { readAloud, setReadAloud, speak, speechAvailable, stop } from '../lib/speech.js'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'

const props = defineProps({
  learner: { type: Object, required: true },
})
const emit = defineEmits(['done', 'change-learner'])

const MAX_STARS_SHOWN = 12
const stars = ref(null) // skills mastered, once known
const today = ref('') // the skill being learned
const warmUp = ref('') // a mastered skill due for a quick review: the lesson starts with it
const allLearned = ref(false)

const hi = computed(() => t('welcome.hi', { name: props.learner.nickname }))
const starsLine = computed(() =>
  stars.value === null ? '' : stars.value ? t('path.learned', { count: stars.value }) : t('path.firstComing'),
)
const plan = computed(() =>
  [
    warmUp.value && t('welcome.warmUp', { skill: warmUp.value }),
    allLearned.value ? t('path.allLearned') : today.value && t('welcome.today', { skill: today.value }),
  ].filter(Boolean),
)

onMounted(async () => {
  try {
    const [path, next] = await Promise.all([
      api.path(props.learner.public_id),
      api.nextSkill(props.learner.public_id),
    ])
    stars.value = path.skills.filter((s) => s.status === 'mastered').length
    today.value = path.skills.find((s) => s.id === path.working_on)?.name ?? ''
    allLearned.value = !path.working_on
    warmUp.value = next.review ? next.name : ''
  } catch {
    // Offline or the hub is busy: the hello still works, and the lesson says the rest.
  }
  speak([hi.value, starsLine.value, ...plan.value].filter(Boolean).join(' '))
})
onBeforeUnmount(stop)
</script>

<template>
  <section class="welcome">
    <header class="top">
      <span class="who">
        <span aria-hidden="true">{{ AVATARS[learner.avatar] ?? '🙂' }}</span>
        {{ learner.nickname }}
      </span>
      <span class="controls">
        <button
          v-if="speechAvailable"
          type="button"
          class="quiet"
          :aria-pressed="readAloud ? 'true' : 'false'"
          @click="setReadAloud(!readAloud), releaseFocusAfterPointer($event)"
        >
          <Icon :name="readAloud ? 'volume-on' : 'volume-off'" /> {{ t('app.readAloud') }}
        </button>
        <button type="button" class="quiet" @click="emit('change-learner')">{{ t('app.changeLearner') }}</button>
      </span>
    </header>

    <div class="hello pop">
      <p class="animal" aria-hidden="true">{{ AVATARS[learner.avatar] ?? '🙂' }}</p>
      <h1>{{ hi }}</h1>
      <p v-if="stars" class="stars" aria-hidden="true">
        <span v-for="n in Math.min(stars, MAX_STARS_SHOWN)" :key="n" :style="{ '--i': n }">⭐</span>
      </p>
      <p v-if="starsLine" class="lead">{{ starsLine }}</p>
      <p v-for="line in plan" :key="line" class="lead">{{ line }}</p>
      <button type="button" class="primary wide" @click="emit('done')">{{ t('welcome.go') }}</button>
    </div>
  </section>
</template>

<style scoped>
.welcome {
  display: grid;
  gap: 1.5rem;
}

.top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 0.5rem;
}

.controls {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.who {
  font-weight: 600;
  font-size: 1.1rem;
}

.who span {
  font-size: 1.6rem;
}

.hello {
  display: grid;
  justify-items: center;
  gap: 0.8rem;
  text-align: center;
}

.hello h1 {
  margin: 0;
}

.animal {
  margin: 0;
  font-size: 5rem;
  line-height: 1;
}

.stars {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 0.15rem;
  margin: 0;
  font-size: 1.8rem;
}

.lead {
  margin: 0;
  max-inline-size: 30rem;
  font-size: 1.2rem;
}

.wide {
  min-inline-size: 14rem;
  font-size: 1.3rem;
}

@media (prefers-reduced-motion: no-preference) {
  .animal {
    animation: wave 900ms ease-in-out 2;
    transform-origin: 50% 90%;
  }
  @keyframes wave {
    25% {
      transform: rotate(-10deg);
    }
    75% {
      transform: rotate(10deg);
    }
  }
  /* The stars come in one after another. */
  .stars span {
    animation: star-in 320ms cubic-bezier(0.2, 0, 0, 1) both;
    animation-delay: calc(var(--i) * 120ms);
  }
  @keyframes star-in {
    from {
      transform: scale(0.2);
      opacity: 0;
    }
  }
}
</style>
