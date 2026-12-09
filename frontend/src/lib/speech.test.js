import { afterEach, describe, expect, it, vi } from 'vitest'
import * as audio from './audio.js'
import { setLanguage, t } from './i18n.js'
import { offlineEnglishVoices, offlineVoices, speak, toSpeech, useClips } from './speech.js'

describe('toSpeech: maths read the way a teacher would say it', () => {
  it.each([
    ['6 + 4 = ?', '6 plus 4 equals what'],
    ['4 + ? = 10', '4 plus what equals 10'],
    ['72 + 18 = ?', '72 plus 18 equals what'],
    ['52 − 17 = ?', '52 minus 17 equals what'],
    ['So 8 + 7 = 15.', 'So 8 plus 7 equals 15.'],
    ['Ones: 7 + 9 = 16.', 'Ones: 7 plus 9 equals 16.'],
  ])('%s', (text, spoken) => {
    expect(toSpeech(text)).toBe(spoken)
  })

  it('keeps the question mark at the end of a sentence for question intonation', () => {
    expect(toSpeech('Count the objects. How many are there?')).toBe(
      'Count the objects. How many are there?',
    )
    expect(toSpeech('What number comes after 39?')).toBe('What number comes after 39?')
  })

  it('leaves hyphenated names alone', () => {
    expect(toSpeech('Well done, Wa-Njeri!')).toBe('Well done, Wa-Njeri!')
  })

  it('says fractions and shillings in words', () => {
    expect(toSpeech('½ of 8')).toBe('a half of 8')
    expect(toSpeech('It costs KSh 20.')).toBe('It costs 20 shillings.')
  })

  it('drops emoji and symbols that would be read out oddly', () => {
    expect(toSpeech('💡 Make 10 first.')).toBe('Make 10 first.')
    expect(toSpeech('⚠️ Use letters only.')).toBe('Use letters only.')
  })
})

describe('offlineEnglishVoices: only voices installed on the device', () => {
  const voice = (name, lang, localService) => ({ name, lang, localService })

  it('never uses online voices, which send the text to a server', () => {
    const voices = [voice('Google US English', 'en-US', false), voice('Google UK', 'en-GB', false)]
    expect(offlineEnglishVoices(voices)).toEqual([])
  })

  it('prefers Kenyan, then British, then US English, and skips other languages', () => {
    const voices = [
      voice('US', 'en-US', true),
      voice('Swahili', 'sw-KE', true),
      voice('Kenya', 'en-KE', true),
      voice('Online Kenya', 'en-KE', false),
      voice('UK', 'en-GB', true),
    ]
    expect(offlineEnglishVoices(voices).map((v) => v.name)).toEqual(['Kenya', 'UK', 'US'])
  })
})

describe('read-aloud follows the learner language', () => {
  afterEach(() => setLanguage('en'))

  const voice = (lang, localService = true) => ({ lang, localService })

  it('picks on-device voices for the language, Kenyan first', () => {
    const voices = [voice('en-US'), voice('sw-TZ'), voice('en-KE'), voice('sw-KE'), voice('sw-KE', false)]
    expect(offlineVoices(voices, 'sw').map((v) => v.lang)).toEqual(['sw-KE', 'sw-TZ'])
    expect(offlineEnglishVoices(voices).map((v) => v.lang)).toEqual(['en-KE', 'en-US'])
    expect(offlineVoices([voice('en-GB')], 'sw')).toEqual([]) // never English for Kiswahili
  })

  it('reads maths with the words of the catalogue', () => {
    expect(toSpeech('6 + ? = 10. KSh 20')).toBe(`6 ${t('speech.plus')} what equals 10. 20 shillings`)
  })
})

describe('speak: a recording when there is one, else the device voice', () => {
  afterEach(() => {
    useClips({})
    vi.restoreAllMocks()
    vi.unstubAllGlobals()
  })

  function fakeVoice() {
    const synth = {
      cancel: vi.fn(),
      speak: vi.fn(),
      getVoices: () => [{ name: 'Local', lang: 'en-GB', localService: true }],
    }
    vi.stubGlobal('speechSynthesis', synth)
    vi.stubGlobal('SpeechSynthesisUtterance', function (text) {
      this.text = text
    })
    return synth
  }

  it('plays the recording for words that have one', async () => {
    const play = vi.spyOn(audio, 'playClip').mockResolvedValue()
    useClips({ 'Well done!': '/audio/en/well-done.opus' })
    speak('Well done!', { force: true })
    expect(play).toHaveBeenCalledWith('/audio/en/well-done.opus')
  })

  it('uses the device voice when the recording will not play', async () => {
    const synth = fakeVoice()
    vi.spyOn(audio, 'playClip').mockRejectedValue(new Error('missing'))
    useClips({ 'Well done!': '/audio/en/well-done.opus' })
    speak('Well done!', { force: true })
    await vi.waitFor(() => expect(synth.speak).toHaveBeenCalled())
  })
})
