import { afterEach, describe, expect, it, vi } from 'vitest'
import { loadClips, playClip, resetClips, stopClip } from './audio.js'

const respond = (body, ok = true) => vi.fn().mockResolvedValue({ ok, json: async () => body })

describe('loadClips: the recordings for a language', () => {
  afterEach(resetClips)

  it('maps the words to file addresses in the language folder', async () => {
    const fetcher = respond({ clips: { 'Well done!': 'well-done.opus', 7: '7.opus' } })
    expect(await loadClips('en', fetcher)).toEqual({
      'Well done!': '/audio/en/well-done.opus',
      7: '/audio/en/7.opus',
    })
    expect(fetcher).toHaveBeenCalledWith('/audio/en/manifest.json')
  })

  it('has none when there is no manifest, or it cannot be fetched', async () => {
    expect(await loadClips('sw', respond({}, false))).toEqual({})
    expect(await loadClips('xx', vi.fn().mockRejectedValue(new Error('offline')))).toEqual({})
  })

  it('fetches each language once', async () => {
    const fetcher = respond({ clips: {} })
    await loadClips('en', fetcher)
    await loadClips('en', fetcher)
    expect(fetcher).toHaveBeenCalledTimes(1)
  })
})

describe('playClip', () => {
  afterEach(stopClip)

  it('plays the file, and stops the last one first', async () => {
    const played = []
    class FakeAudio {
      constructor(url) {
        this.url = url
        this.pause = vi.fn()
        played.push(this)
      }
      play = () => Promise.resolve()
    }
    await playClip('/audio/en/1.opus', FakeAudio)
    await playClip('/audio/en/2.opus', FakeAudio)
    expect(played.map((a) => a.url)).toEqual(['/audio/en/1.opus', '/audio/en/2.opus'])
    expect(played[0].pause).toHaveBeenCalled()
  })

  it('fails when the file will not play or there is no audio, so the voice takes over', async () => {
    class Broken {
      play = () => Promise.reject(new Error('not found'))
      pause() {}
    }
    await expect(playClip('/audio/en/x.opus', Broken)).rejects.toThrow('not found')
    await expect(playClip('/audio/en/x.opus', null)).rejects.toThrow('No audio support')
  })
})
