// Read-aloud for children who are still learning to read.
//
// Uses the browser's built-in speech (Web Speech API) with voices for the learner's
// language (lib/i18n.js) that are installed on the device only. Online voices (like
// Chrome's "Google" voices) are never used, because they send the text to a server.
// If there is no on-device voice for the language, the read-aloud buttons are hidden.

import { computed, ref } from 'vue'
import { language, t } from './i18n.js'

const STORAGE_KEY = 'arcx:read-aloud'
const RATE = 0.9 // a little slower than normal, for young listeners

// Turn maths text into words a child should hear: "6 + ? = 10" -> "6 plus what equals 10".
// The words are the learner's language (speech.* in src/locales).
export function toSpeech(text) {
  return text
    .replace(/(\d)\s*\+\s*(?=[\d?])/g, `$1 ${t('speech.plus')} `)
    .replace(/(\d)\s*[−-]\s*(?=[\d?])/g, `$1 ${t('speech.minus')} `)
    .replace(/\s*=\s*/g, ` ${t('speech.equals')} `)
    .replace(/(^|\s)\?(?=\s|$|[.,])/g, `$1${t('speech.what')}`)
    .replace(/½/g, t('speech.half'))
    .replace(/¼/g, t('speech.quarter'))
    .replace(/KSh\s?(\d+)/g, (_, n) => t('speech.shillings', { n }))
    .replace(/[💡🎉✓⚠️]/gu, '')
    .replace(/\s+/g, ' ')
    .trim()
}

export const speechSupported =
  typeof window !== 'undefined' &&
  'speechSynthesis' in window &&
  typeof window.SpeechSynthesisUtterance === 'function'

// Kenyan voices first, then the closest others; any other voice of the language after.
const PREFERRED = { en: ['en-KE', 'en-GB', 'en-US'], sw: ['sw-KE', 'sw-TZ'] }

// On-device voices for a language, best first.
export function offlineVoices(voices, code = 'en') {
  const order = PREFERRED[code] ?? []
  const rank = (v) => (order.includes(v.lang) ? order.indexOf(v.lang) : order.length)
  return voices
    .filter((v) => v.localService && v.lang?.toLowerCase().split(/[-_]/)[0] === code)
    .sort((a, b) => rank(a) - rank(b))
}

export const offlineEnglishVoices = (voices) => offlineVoices(voices, 'en')

// True while the device has an on-device voice for the learner's language. Voices can
// load late, so listen for "voiceschanged". Some devices (e.g. Linux without speech
// packages) have none.
const voices = ref([])
export const speechAvailable = computed(() => offlineVoices(voices.value, language.value).length > 0)

if (speechSupported) {
  const update = () => {
    voices.value = window.speechSynthesis.getVoices()
  }
  update()
  window.speechSynthesis.addEventListener?.('voiceschanged', update)
}

function loadEnabled() {
  try {
    return localStorage.getItem(STORAGE_KEY) !== 'off'
  } catch {
    return true // storage can be blocked; default to reading aloud
  }
}

// On by default: the youngest learners need it most.
export const readAloud = ref(loadEnabled())

export function setReadAloud(on) {
  readAloud.value = on
  try {
    localStorage.setItem(STORAGE_KEY, on ? 'on' : 'off')
  } catch {
    // Not saved, but still works for this visit.
  }
  if (!on) stop()
}


// Say `text` now, replacing anything already being said.
// `force` speaks even when read-aloud is off (for the repeat button).
export function speak(text, { force = false } = {}) {
  if (!speechAvailable.value || !text || (!readAloud.value && !force)) return
  const synth = window.speechSynthesis
  synth.cancel()
  const voice = offlineVoices(synth.getVoices(), language.value)[0]
  if (!voice) return
  const utterance = new window.SpeechSynthesisUtterance(toSpeech(text))
  utterance.voice = voice
  utterance.lang = voice.lang
  utterance.rate = RATE
  synth.speak(utterance)
}

export function stop() {
  if (speechSupported) window.speechSynthesis.cancel()
}
