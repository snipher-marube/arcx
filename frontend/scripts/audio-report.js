// Checks the bundled recordings and lists the words that have none yet.
//
//   npm run audio
//
// For each language in public/audio/: every manifest entry must name an .opus file that
// exists (the build of the manifest fails the tests otherwise), then it lists the
// children's words in src/locales/<language>.json and the numbers 0-20 (said while
// counting) that have no recording. See src/lib/audio.js for the manifest format.
import { existsSync, readdirSync, readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = join(dirname(fileURLToPath(import.meta.url)), '..')
export const AUDIO = join(ROOT, 'public', 'audio')
// The parts of the catalogue children hear; teachers' screens aren't read aloud.
const SPOKEN = ['lesson', 'placement', 'hints', 'ask', 'timer', 'pads']
const NUMBERS = Array.from({ length: 21 }, (_, n) => String(n))

// Problems with a language's manifest: [] when it is fine.
export function checkManifest(dir) {
  let manifest
  try {
    manifest = JSON.parse(readFileSync(join(dir, 'manifest.json'), 'utf8'))
  } catch (e) {
    return [`manifest.json: ${e.message}`]
  }
  const clips = manifest?.clips
  if (typeof clips !== 'object' || clips === null || Array.isArray(clips)) {
    return ['manifest.json: needs a "clips" object of words -> file']
  }
  const problems = []
  for (const [words, file] of Object.entries(clips)) {
    if (!words.trim()) problems.push('an entry has no words')
    else if (words !== words.trim()) problems.push(`"${words}": no spaces at the ends`)
    if (typeof file !== 'string' || !file.endsWith('.opus')) {
      problems.push(`"${words}": the file must be an .opus file`)
    } else if (file.includes('/') || !existsSync(join(dir, file))) {
      problems.push(`"${words}": ${file} is not in this folder`)
    }
  }
  return problems
}

// Words a child hears that have a fixed text (no {blanks} to fill in), plus 0-20.
export function wordsToRecord(catalogue) {
  const texts = (node) =>
    typeof node === 'string'
      ? [node]
      : node && typeof node === 'object'
        ? Object.values(node).flatMap(texts)
        : []
  const fixed = SPOKEN.flatMap((ns) => texts(catalogue[ns])).filter((s) => !s.includes('{'))
  return [...new Set([...NUMBERS, ...fixed])]
}

function main() {
  let failed = false
  const languages = existsSync(AUDIO) ? readdirSync(AUDIO) : []
  for (const language of languages) {
    const dir = join(AUDIO, language)
    const problems = checkManifest(dir)
    failed ||= problems.length > 0
    for (const p of problems) console.log(`${language}: ${p}`)
    const catalogue = join(ROOT, 'src', 'locales', `${language}.json`)
    if (problems.length || !existsSync(catalogue)) continue
    const clips = JSON.parse(readFileSync(join(dir, 'manifest.json'), 'utf8')).clips
    const missing = wordsToRecord(JSON.parse(readFileSync(catalogue, 'utf8'))).filter(
      (w) => !(w in clips),
    )
    console.log(`${language}: ${Object.keys(clips).length} recordings, ${missing.length} to record:`)
    for (const w of missing) console.log(`  ${w}`)
  }
  if (failed) process.exit(1)
}

if (process.argv[1] === fileURLToPath(import.meta.url)) main()
