// The words the app shows and says, from src/locales/<language>.json.
//
//   t('pads.check')                        -> "Check"
//   t('lesson.learned', { skill: 'Add' })  -> "You learned Add!"   ({skill} is filled in)
//   t('things.goat', { count: 2 })         -> "goats"   (an entry with "one" and "other")
//
// Keys are grouped by screen. A key missing from a language falls back to English.
// The language is the learner's (App.vue sets it when one is chosen; read-aloud
// follows it). Only English exists for now; Kiswahili comes in PR-11.
import { ref } from 'vue'
import en from '../locales/en.json'

const CATALOGUES = { en }
// A ref, so read-aloud (lib/speech.js) and screens follow a change.
export const language = ref('en')

export function setLanguage(code) {
  language.value = code in CATALOGUES ? code : 'en'
}

function lookup(catalogue, key) {
  return key.split('.').reduce((node, part) => node?.[part], catalogue)
}

export function t(key, params = {}) {
  let text = lookup(CATALOGUES[language.value], key) ?? lookup(en, key)
  if (text && typeof text === 'object' && 'other' in text) {
    text = params.count === 1 ? text.one : text.other
  }
  if (typeof text !== 'string') throw new Error(`No text for "${key}" in src/locales/en.json`)
  return text.replace(/\{(\w+)\}/g, (all, name) => (name in params ? String(params[name]) : all))
}

// Every key in a catalogue, as "screen.key", for the coverage test.
export function keysOf(catalogue, prefix = '') {
  return Object.entries(catalogue).flatMap(([k, v]) =>
    typeof v === 'object' && !('other' in v) ? keysOf(v, `${prefix}${k}.`) : [`${prefix}${k}`],
  )
}
