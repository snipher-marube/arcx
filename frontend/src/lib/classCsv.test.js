import { describe, expect, it } from 'vitest'
import { classCsv, csvFilename } from './classCsv.js'

const OVERVIEW = {
  skills: [
    { id: 'count-to-20', name: 'Count objects to 20', grade: 1 },
    { id: 'add-within-10', name: 'Add within 10', grade: 1 },
  ],
  learners: [
    {
      nickname: 'Amani',
      working_on: 'add-within-10',
      mastered: 1,
      last_practised: '2026-12-05T09:30:00',
      statuses: { 'count-to-20': 'mastered', 'add-within-10': 'practising' },
      mistakes: [{ note: 'Writes 7 + 5 as 75.' }, { note: 'Says "one more", then counts back.' }],
    },
    {
      nickname: '=Baraka',
      working_on: null,
      mastered: 2,
      last_practised: null,
      statuses: { 'count-to-20': 'mastered', 'add-within-10': 'mastered' },
      mistakes: [],
    },
  ],
}

const lines = (text) => text.replace(/^﻿/, '').trimEnd().split('\r\n')

describe('classCsv', () => {
  it('has a header with every skill, and a row per learner', () => {
    const [header, amani] = lines(classCsv(OVERVIEW))
    expect(header).toBe(
      '"Learner","Working on","Skills mastered (of 2)","Last practised",' +
        '"Keeps making these mistakes","Grade 1: Count objects to 20","Grade 1: Add within 10"',
    )
    expect(amani).toBe(
      '"Amani","Add within 10","1","2026-12-05",' +
        '"Writes 7 + 5 as 75.; Says ""one more"", then counts back.","mastered","practising"',
    )
  })

  it('opens as UTF-8 in Excel', () => {
    expect(classCsv(OVERVIEW).startsWith('﻿')).toBe(true)
  })

  it("stops a nickname from running as a spreadsheet formula, and says who's done", () => {
    const baraka = lines(classCsv(OVERVIEW))[2]
    expect(baraka.startsWith('"\'=Baraka","Mastered every skill","2",""')).toBe(true)
  })

  it('names the file with the date', () => {
    expect(csvFilename(new Date(2026, 11, 7, 12))).toBe('tally-class-progress-2026-12-07.csv')
  })
})
