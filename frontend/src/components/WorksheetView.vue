<script setup>
// A worksheet to print for one skill: problems for the class on the first page, and an
// answer key for the teacher on the next, naming the mistake behind common wrong answers.
import { computed, onMounted, ref } from 'vue'
import { api } from '../lib/api.js'
import { questionText, visualFor } from '../lib/counting.js'
import { t } from '../lib/i18n.js'
import ProblemVisual from './ProblemVisual.vue'

const props = defineProps({ skill: { type: Object, required: true } })
const emit = defineEmits(['back'])

const problems = ref([])
const error = ref('')
// Each mistake is written out once, with a letter the key's lines point to.
const notes = computed(() => [
  ...new Set(problems.value.flatMap((p) => p.mistakes.map((m) => m.teacher_note))),
])
const letter = (note) => String.fromCharCode(65 + notes.value.indexOf(note))

async function load() {
  error.value = ''
  try {
    // The ids only pick which things a counting picture shows.
    problems.value = (await api.worksheet(props.skill.id)).map((p, i) => ({
      ...p,
      id: `${props.skill.id}-${Date.now()}-${i}`,
    }))
  } catch (e) {
    error.value = e.message
  }
}

const print = () => window.print()

onMounted(load)
</script>

<template>
  <section class="worksheet">
    <div class="actions no-print">
      <button type="button" class="primary" :disabled="!problems.length" @click="print">
        {{ t('worksheet.print') }}
      </button>
      <button type="button" @click="load">{{ t('worksheet.new') }}</button>
      <button type="button" @click="emit('back')">{{ t('worksheet.back') }}</button>
    </div>
    <p class="hint no-print">
      {{ t('worksheet.hint') }}
    </p>

    <p v-if="error" role="alert" class="error no-print">
      {{ error }}
      <button type="button" @click="load">{{ t('app.tryAgain') }}</button>
    </p>

    <template v-if="problems.length">
      <article class="sheet">
        <h1>{{ skill.name }}</h1>
        <p class="name">{{ t('worksheet.name') }} <span class="line" /></p>
        <ol class="problems">
          <li v-for="p in problems" :key="p.id">
            <p class="question">{{ questionText(p) }}</p>
            <ProblemVisual v-if="visualFor(p)" :visual="visualFor(p)" :seed="p.id" />
            <p v-if="p.choices.length" class="choices">
              {{ t('worksheet.circle') }} <span v-for="c in p.choices" :key="c">{{ c }}</span>
            </p>
            <p v-else class="blank">{{ t('worksheet.answer') }} <span class="line short" /></p>
          </li>
        </ol>
      </article>

      <article class="sheet key">
        <h1>{{ t('worksheet.key', { skill: skill.name }) }}</h1>
        <ol class="answers">
          <li v-for="p in problems" :key="p.id">
            <strong>{{ p.answer }}</strong>
            <span v-for="m in p.mistakes" :key="m.teacher_note" class="wrong">
              {{ m.answers.join(t('worksheet.or')) }} → {{ letter(m.teacher_note) }}
            </span>
          </li>
        </ol>
        <template v-if="notes.length">
          <h2>{{ t('worksheet.means') }}</h2>
          <dl class="notes">
            <template v-for="n in notes" :key="n">
              <dt>{{ letter(n) }}</dt>
              <dd>{{ n }}</dd>
            </template>
          </dl>
        </template>
      </article>
    </template>
  </section>
</template>

<style scoped>
.worksheet {
  display: grid;
  gap: 1.2rem;
}

.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.6rem;
}

.hint {
  color: var(--muted);
  margin: 0;
}

.sheet h1 {
  font-size: 1.4rem;
  margin: 0 0 0.6rem;
}

.problems {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(15rem, 1fr));
  gap: 1.4rem 2rem;
  padding-inline-start: 1.6rem;
}

.problems > li {
  break-inside: avoid;
}

.question {
  margin: 0 0 0.4rem;
  font-size: 1.3rem;
  font-weight: 600;
}

.choices span {
  margin-inline-start: 1rem;
}

.line {
  display: inline-block;
  inline-size: 14rem;
  border-block-end: 1px solid currentColor;
}

.line.short {
  inline-size: 5rem;
}

.answers li {
  margin-block-end: 0.3rem;
}

.wrong {
  margin-inline-start: 1.2rem;
  color: var(--muted);
}

.key h2 {
  font-size: 1.1rem;
  margin: 1.2rem 0 0.4rem;
}

.notes {
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 0.3rem 0.8rem;
  margin: 0;
}

.notes dt {
  font-weight: 600;
}

.notes dd {
  margin: 0;
}

.error {
  color: var(--try);
  font-weight: 600;
}

@media print {
  .no-print {
    display: none;
  }

  .worksheet {
    color: #000;
    background: #fff;
  }

  .key {
    break-before: page;
  }

  /* Three to a row, with smaller pictures, so a sheet with clocks or coins stays short. */
  .problems {
    grid-template-columns: repeat(3, 1fr);
  }

  .problems > li > :not(p) {
    zoom: 0.6;
  }
}
</style>
