import { mkdtempSync, readdirSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { AUDIO, checkManifest, wordsToRecord } from './audio-report.js'

function folder(manifest, files = []) {
  const dir = mkdtempSync(join(tmpdir(), 'arcx-audio-'))
  writeFileSync(join(dir, 'manifest.json'), typeof manifest === 'string' ? manifest : JSON.stringify(manifest))
  for (const f of files) writeFileSync(join(dir, f), '')
  return dir
}

describe('checkManifest', () => {
  it('passes the manifests shipped with the app', () => {
    for (const language of readdirSync(AUDIO)) expect(checkManifest(join(AUDIO, language))).toEqual([])
  })

  it('passes a manifest whose files are all there', () => {
    expect(checkManifest(folder({ clips: { 'Well done!': 'well-done.opus' } }, ['well-done.opus']))).toEqual([])
  })

  it('reports missing files, other formats, files elsewhere and untidy words', () => {
    const dir = folder(
      { clips: { 'Well done!': 'gone.opus', Hi: 'hi.mp3', ' Try again ': 'try.opus', Up: '../up.opus' } },
      ['try.opus'],
    )
    expect(checkManifest(dir)).toEqual([
      '"Well done!": gone.opus is not in this folder',
      '"Hi": the file must be an .opus file',
      '" Try again ": no spaces at the ends',
      '"Up": ../up.opus is not in this folder',
    ])
  })

  it('reports a broken or wrongly shaped manifest', () => {
    expect(checkManifest(folder('{ not json'))[0]).toMatch(/^manifest.json: /)
    expect(checkManifest(folder({ clips: [] }))).toEqual(['manifest.json: needs a "clips" object of words -> file'])
  })
})

describe('wordsToRecord', () => {
  it('lists 0-20 and the fixed words children hear, not words with blanks or teacher screens', () => {
    const words = wordsToRecord({
      lesson: { again: 'Try again!', done: 'Well done, {name}!' },
      classView: { title: 'Class progress' },
    })
    expect(words.slice(0, 3)).toEqual(['0', '1', '2'])
    expect(words).toContain('Try again!')
    expect(words).not.toContain('Well done, {name}!')
    expect(words).not.toContain('Class progress')
  })
})
