import { readFileSync, readdirSync } from 'node:fs'
import { resolve } from 'node:path'
import { afterEach, describe, expect, it } from 'vitest'
import en from '../locales/en.json'
import { hardcodedText } from './hardcoded.js'
import { keysOf, setLanguage, t } from './i18n.js'

const SRC = resolve(__dirname, '..')
const read = (path) => readFileSync(resolve(SRC, path), 'utf8')

describe('t', () => {
  afterEach(() => setLanguage('en'))

  it('looks up a key and fills in the blanks', () => {
    expect(t('pads.check')).toBe('Check')
    expect(t('lesson.learned', { skill: 'Add within 10' })).toBe('You learned Add within 10!')
  })

  it('picks one or other by count', () => {
    expect(t('path.learned', { count: 1 })).toBe('You have learned 1 skill! ⭐')
    expect(t('path.learned', { count: 3 })).toBe('You have learned 3 skills! ⭐')
    expect(t('things.butterfly', { count: 2 })).toBe('butterflies')
  })

  it('falls back to English for a language it does not have', () => {
    setLanguage('xx')
    expect(t('pads.check')).toBe('Check')
  })

  it('refuses a key that does not exist, so a typo fails a test', () => {
    expect(() => t('pads.chek')).toThrow('pads.chek')
  })
})

// --- Every key the code uses is in en.json ----------------------------------------

const sourceFiles = (dir) =>
  readdirSync(resolve(SRC, dir), { withFileTypes: true }).flatMap((e) =>
    e.isDirectory()
      ? sourceFiles(`${dir}/${e.name}`)
      : /\.(js|vue)$/.test(e.name) && !e.name.includes('.test.')
        ? [`${dir}/${e.name}`]
        : [],
  )

describe('the English catalogue', () => {
  const keys = new Set(keysOf(en))
  const sections = Object.keys(en).join('|')
  const files = [...sourceFiles('components'), ...sourceFiles('lib'), 'App.vue']

  it('has every key the code uses', () => {
    const used = new RegExp(`['\`]((?:${sections})\\.[\\w.]+?)(\\.\\$\\{|['\`])`, 'g')
    const missing = []
    for (const file of files) {
      for (const [, key, end] of read(file).matchAll(used)) {
        // `things.${name}` names a group: the group must exist.
        const found = end === "'" || end === '`' ? keys.has(key) : [...keys].some((k) => k.startsWith(`${key}.`))
        if (!found) missing.push(`${file}: ${key}`)
      }
    }
    expect(missing).toEqual([])
  })
})

// --- No English written straight into a screen -----------------------------------

// shortcut: learner screens only; PR-10b moves the teacher screens and checks every component.
const CHECKED = [
  'App.vue',
  'components/AskView.vue',
  'components/ChoicePad.vue',
  'components/HintPanel.vue',
  'components/LearnerPicker.vue',
  'components/LessonView.vue',
  'components/NumberPad.vue',
  'components/PinPad.vue',
  'components/PlacementView.vue',
  'components/ProblemVisual.vue',
  'components/SkillPath.vue',
]

describe('screens', () => {
  it.each(CHECKED)('%s has no hard-coded words', (file) => {
    expect(hardcodedText(read(file))).toEqual([])
  })
})

describe('hardcodedText', () => {
  const vue = (template) => `<template>${template}</template>`

  it('finds words between tags and in attributes people read or hear', () => {
    expect(hardcodedText(vue('<p>Try again</p><input placeholder="Like 7 + 5">'))).toEqual([
      'Try again',
      'placeholder="Like 7 + 5"',
    ])
    expect(hardcodedText(vue('<h1 :aria-label="`Question: ${q}`">{{ ok ? \'Yes\' : no }}</h1>'))).toHaveLength(2)
  })

  it('lets through t(), names, numbers, symbols and the app name', () => {
    const fine = vue(
      '<p>{{ t(\'a.b\') }} {{ learner.nickname }}</p><b>🔊 ⌫ 0 ?</b><span>ARC<sub>x</sub> KSh</span>' +
        '<i :aria-label="t(\'a.b\', { n: `${x}` })" class="big quiet" />',
    )
    expect(hardcodedText(fine)).toEqual([])
  })
})
