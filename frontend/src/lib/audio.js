// Recorded read-aloud: real voices, bundled with the app, for words children hear most.
//
// public/audio/<language>/manifest.json lists the recordings for a language:
//   { "clips": { "Well done!": "well-done.opus", "7": "7.opus" } }
// Each key is the exact words, as the app would say them; each value is an Opus file in
// the same folder. When the words to say match a key, the file plays; anything else,
// or a file that won't play, falls back to the device's own voice (lib/speech.js). A
// changed message stops matching its old recording, so a child never hears old words.
// Re-recorded files need a new name: the service worker keeps files it has seen.
//
// `npm run audio` reports which words have no recording yet.

const base = (language) => `/audio/${language}/`
const manifests = {} // language -> Promise of its clips

// The recordings for a language: words -> file URL. Empty when there are none (no
// manifest yet, or offline before it was ever fetched).
export function loadClips(language, fetcher = fetch) {
  manifests[language] ??= fetcher(`${base(language)}manifest.json`)
    .then((res) => (res.ok ? res.json() : { clips: {} }))
    .then((m) =>
      Object.fromEntries(
        Object.entries(m.clips ?? {}).map(([words, file]) => [words, base(language) + file]),
      ),
    )
    .catch(() => ({}))
  return manifests[language]
}

let playing = null

// Play a recording. Resolves once it starts; rejects if it can't (missing file, no
// audio support, autoplay blocked), so the caller can fall back to the device voice.
export async function playClip(url, AudioClass = globalThis.Audio) {
  stopClip()
  if (typeof AudioClass !== 'function') throw new Error('No audio support')
  playing = new AudioClass(url)
  await playing.play()
}

export function stopClip() {
  playing?.pause()
  playing = null
}

// For tests: forget loaded manifests.
export function resetClips() {
  for (const key of Object.keys(manifests)) delete manifests[key]
}
