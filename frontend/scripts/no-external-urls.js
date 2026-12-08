// Fails the build if the built app mentions any web address, so nothing can load from
// the internet (CDNs, fonts, analytics). Runs after `vite build` (npm run build).
// Allowed: XML namespace names (never fetched) and Vue's error-help link (only shown
// in the console).
import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'

const ALLOWED = [
  /^http:\/\/www\.w3\.org\//,
  /^https:\/\/vuejs\.org\/error-reference\//,
]
const TEXT = /\.(html|js|css|json|webmanifest|svg)$/

function* files(dir) {
  for (const name of readdirSync(dir)) {
    const path = join(dir, name)
    if (statSync(path).isDirectory()) yield* files(path)
    else if (TEXT.test(name)) yield path
  }
}

export function externalUrls(text) {
  return [...text.matchAll(/https?:\/\/[^\s"'`)<>\\]+/g)]
    .map((m) => m[0])
    .filter((url) => !ALLOWED.some((ok) => ok.test(url)))
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const dir = process.argv[2] ?? 'dist'
  const found = [...files(dir)].flatMap((f) => externalUrls(readFileSync(f, 'utf8')).map((u) => `${f}: ${u}`))
  if (found.length) {
    console.error(`External web addresses in the build (the app must work offline):\n${found.join('\n')}`)
    process.exit(1)
  }
  console.log('No external web addresses in the build.')
}
