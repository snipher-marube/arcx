<script setup>
// The frame around the grown-ups' screens: a sidebar to move between this week's
// home, then the screens the signed-in PIN opens, and a way back to the learners
// (which signs out: App.vue).
// The screen itself goes in the slot.
import { grownUps } from '../lib/api.js'
import { t } from '../lib/i18n.js'
import Icon from './Icon.vue'
import Logo from './Logo.vue'

import { computed } from 'vue'

const props = defineProps({ screen: { type: String, required: true } })
const emit = defineEmits(['go', 'exit'])

// `role`: the PIN that opens the screen (services/hub_pin.py). Others are left out.
const NAV = [
  { screen: 'grown-ups', icon: 'map' },
  { screen: 'plan', icon: 'calendar', label: t('plan.title'), role: 'teacher' },
  { screen: 'class', icon: 'users', label: t('classView.title'), role: 'teacher' },
  { screen: 'report', icon: 'clipboard-list', label: t('report.nav'), role: 'teacher' },
  { screen: 'teach', icon: 'presentation', label: t('picker.teach'), role: 'teacher' },
  { screen: 'timer', icon: 'timer', label: t('picker.timer'), role: 'teacher' },
  { screen: 'usage', icon: 'bar-chart', label: t('usage.title'), role: 'hub' },
  { screen: 'packs', icon: 'package', label: t('packs.title'), role: 'hub' },
  { screen: 'health', icon: 'activity', label: t('health.title'), role: 'hub' },
]
// Every screen says whose it is: the home, who is signed in; the others, their role.
const who = computed(() => (grownUps.who() ? t(`roles.${grownUps.who()}`) : null))
const label = (item) => item.label ?? (who.value ? t('frame.home', { role: who.value }) : t('frame.nav'))
const screenRole = computed(() => {
  const role = NAV.find((i) => i.screen === props.screen)?.role
  return role ? t('frame.screenFor', { role: t(`roles.${role}`) }) : null
})
</script>

<template>
  <div class="frame">
    <aside class="sidebar">
      <p class="brand"><Logo /></p>
      <p v-if="who" class="who">{{ t('frame.signedInAs') }} <strong>{{ who }}</strong></p>
      <nav :aria-label="t('frame.nav')">
        <ul>
          <li v-for="item in NAV.filter((i) => !i.role || grownUps.can(i.role))" :key="item.screen">
            <button
              type="button"
              class="nav-item"
              :aria-current="item.screen === screen ? 'page' : undefined"
              @click="emit('go', item.screen)"
            >
              <Icon :name="item.icon" />
              {{ label(item) }}
            </button>
          </li>
        </ul>
      </nav>
      <button type="button" class="nav-item exit" @click="emit('exit')">
        <Icon name="arrow-left" />
        {{ t('frame.exit') }}
      </button>
    </aside>
    <main class="content">
      <p v-if="screenRole" class="role-tag">{{ screenRole }}</p>
      <slot />
    </main>
  </div>
</template>

<style scoped>
.frame {
  display: grid;
  grid-template-columns: 240px minmax(0, 1fr);
  min-block-size: 100vh;
  background: var(--frame-bg);
}

.sidebar {
  position: sticky;
  inset-block-start: 0;
  align-self: start;
  display: flex;
  flex-direction: column;
  gap: 24px;
  block-size: 100vh;
  padding: 20px 12px;
  border-inline-end: 1px solid var(--hairline);
  background: var(--sidebar);
}

.brand {
  margin: 0;
  padding-inline: 10px;
  color: var(--brand);
  font-size: 22px;
}

nav ul {
  display: grid;
  gap: 2px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.frame .nav-item {
  justify-content: flex-start;
  gap: 10px;
  inline-size: 100%;
  min-block-size: 36px;
  padding: 0 10px;
  border-color: transparent;
  border-radius: 8px;
  background: transparent;
  color: var(--text-2);
  text-align: start;
}

.frame .nav-item[aria-current='page'] {
  border-color: var(--hairline);
  background: var(--surface);
  color: var(--text);
}

.exit {
  margin-block-start: auto;
}

.who {
  margin: -12px 0 0;
  padding-inline: 10px;
  color: var(--muted);
  font-size: 13px;
}

.who strong {
  display: block;
  color: var(--text);
}

/* Whose screen this is, above its own title. */
.role-tag {
  inline-size: fit-content;
  margin: 0 0 12px;
  padding: 2px 10px;
  border: 1px solid var(--hairline);
  border-radius: 999px;
  background: var(--surface);
  color: var(--text-2);
  font-size: 12px;
  font-weight: 500;
}

@media print {
  .role-tag {
    display: none;
  }
}

.content {
  inline-size: min(100%, 1440px);
  padding: 32px;
}

/* A printed worksheet is the page alone. */
@media print {
  .frame {
    display: block;
    background: none;
  }
  .sidebar {
    display: none;
  }
  .content {
    inline-size: auto;
    padding: 0;
  }
}

/* Small screens: the sidebar becomes a bar across the top. */
@media (max-width: 760px) {
  .frame {
    grid-template-columns: minmax(0, 1fr);
  }
  .sidebar {
    position: static;
    flex-direction: row;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 16px;
    block-size: auto;
    padding: 12px 16px;
    border-inline-end: 0;
    border-block-end: 1px solid var(--hairline);
  }
  nav {
    order: 3;
    inline-size: 100%;
  }
  nav ul {
    display: flex;
    flex-wrap: wrap;
  }
  .frame .nav-item {
    inline-size: auto;
  }
  .exit {
    margin: 0 0 0 auto;
  }
  .content {
    padding: 20px 16px;
  }
}
</style>
