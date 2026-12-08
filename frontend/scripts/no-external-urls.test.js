import { describe, expect, it } from 'vitest'
import { externalUrls } from './no-external-urls.js'

describe('externalUrls', () => {
  it('finds web addresses but allows XML namespaces and the Vue error link', () => {
    const text = `a="http://www.w3.org/2000/svg" b='https://cdn.example.com/x.js'
      c="https://vuejs.org/error-reference/#runtime-1" d=http://192.168.1.2:8000/`
    expect(externalUrls(text)).toEqual(['https://cdn.example.com/x.js', 'http://192.168.1.2:8000/'])
  })
})
