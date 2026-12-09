<script setup>
// This week: up to three groups to teach, from GET /api/classes/{id}/plan. Made for a
// teacher's phone (360px and up). One tap on a group opens Teach the class on its
// skill, already running; another opens its worksheet.
import { onMounted, ref } from 'vue'
import { AVATARS, api } from '../lib/api.js'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'

// The class to plan for. None on a single-class install: then the first (only) class.
const props = defineProps({ schoolClass: { type: Object, default: null } })
const emit = defineEmits(['teach'])

const groups = ref(null)
const error = ref('')

onMounted(async () => {
  try {
    const id = props.schoolClass?.id ?? (await api.classes())[0]?.id
    groups.value = id ? (await api.plan(id)).groups : []
  } catch (e) {
    error.value = e.message
  }
})

const activity = (group) => group.activities.find((a) => a.kind === 'class-activity')
</script>

<template>
  <section class="plan">
    <header>
      <h1>{{ schoolClass ? t('plan.titleFor', { name: schoolClass.name }) : t('plan.title') }}</h1>
      <p class="lead">{{ t('plan.lead') }}</p>
    </header>

    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-else-if="groups === null" class="muted">{{ t('plan.loading') }}</p>
    <p v-else-if="!groups.length" class="empty">{{ t('plan.empty') }}</p>

    <ol v-else class="groups">
      <li v-for="(group, i) in groups" :key="group.skill_id" class="group">
        <p class="number" aria-hidden="true">{{ i + 1 }}</p>
        <h2>{{ group.skill_name }}</h2>
        <p class="sentence">{{ group.sentence }}</p>
        <ul class="learners" :aria-label="t('plan.learners')">
          <li v-for="lr in group.learners" :key="lr.id">
            <span aria-hidden="true">{{ AVATARS[lr.avatar] ?? '🙂' }}</span> {{ lr.nickname }}
          </li>
        </ul>
        <div class="actions">
          <button type="button" class="primary" @click="emit('teach', { skillId: group.skill_id })">
            <Icon name="presentation" /> {{ t('plan.teach') }}
          </button>
          <button
            type="button"
            @click="emit('teach', { skillId: group.skill_id, worksheet: true })"
          >
            <Icon name="printer" /> {{ t('plan.worksheet') }}
          </button>
        </div>
        <div v-if="activity(group)" class="activity">
          <h3><Icon name="users" /> {{ t('plan.activity') }}</h3>
          <p>{{ activity(group).text }}</p>
        </div>
      </li>
    </ol>
  </section>
</template>

<style scoped>
.plan {
  display: grid;
  gap: 20px;
  inline-size: min(100%, 40rem);
}

h1 {
  margin: 0;
  font-size: 22px;
  line-height: 1.25;
}

.lead,
.muted,
.empty {
  margin: 4px 0 0;
  color: var(--muted);
}

.empty {
  padding: 16px;
  border: 1px dashed var(--border);
  border-radius: 12px;
}

.error {
  color: var(--try);
  font-weight: 600;
}

.groups {
  display: grid;
  gap: 16px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.group {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 8px 12px;
  padding: 16px;
  border: 1px solid var(--hairline);
  border-radius: 12px;
  background: var(--surface);
}

.group > :not(.number, h2) {
  grid-column: 1 / -1;
}

.number {
  display: grid;
  place-items: center;
  inline-size: 28px;
  block-size: 28px;
  margin: 0;
  border-radius: 50%;
  background: var(--brand-soft);
  color: var(--brand);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

h2 {
  align-self: center;
  margin: 0;
  font-size: 17px;
}

.sentence {
  margin: 0;
  line-height: 1.55;
}

.learners {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.learners li {
  padding: 2px 10px;
  border-radius: 999px;
  background: var(--raised);
  font-size: 14px;
}

.actions {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
  margin-block-start: 4px;
}

/* A phone in one hand: big, full-width buttons for the main step. */
.actions button {
  min-block-size: 44px;
}

@media (max-width: 380px) {
  .actions {
    grid-template-columns: 1fr;
  }
}

.activity {
  padding: 12px 14px;
  border-radius: 10px;
  background: var(--try-soft);
}

.activity h3 {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0 0 4px;
  font-size: 14px;
}

.activity p {
  margin: 0;
  line-height: 1.55;
}
</style>
