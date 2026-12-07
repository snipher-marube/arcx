// Class progress as a CSV file for a spreadsheet (Excel, LibreOffice, Google Sheets),
// built from the class view's own data and saved on this computer. Nothing is sent.

const STATUS_WORDS = { mastered: 'mastered', practising: 'practising', 'not-started': '' }

// Quote every cell. A cell starting with = + - @ would run as a formula in a
// spreadsheet, so it gets a leading ' (nicknames are typed by children).
function cell(value) {
  let text = String(value ?? '')
  if (/^[=+\-@\t\r]/.test(text)) text = `'${text}`
  return `"${text.replaceAll('"', '""')}"`
}

function day(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

export function classCsv(overview) {
  const skillName = Object.fromEntries(overview.skills.map((s) => [s.id, s.name]))
  const header = [
    'Learner',
    'Working on',
    `Skills mastered (of ${overview.skills.length})`,
    'Last practised',
    'Keeps making these mistakes',
    ...overview.skills.map((s) => `Grade ${s.grade}: ${s.name}`),
  ]
  const rows = overview.learners.map((lr) => [
    lr.nickname,
    lr.working_on ? skillName[lr.working_on] : 'Mastered every skill',
    lr.mastered,
    day(lr.last_practised),
    lr.mistakes.map((m) => m.note).join('; '),
    ...overview.skills.map((s) => STATUS_WORDS[lr.statuses[s.id]] ?? ''),
  ])
  // CRLF line ends and a byte order mark, so Excel opens it as UTF-8.
  return '﻿' + [header, ...rows].map((row) => row.map(cell).join(',')).join('\r\n') + '\r\n'
}

export function saveCsv(text, filename) {
  const url = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8' }))
  const link = Object.assign(document.createElement('a'), { href: url, download: filename })
  link.click()
  URL.revokeObjectURL(url)
}

export const csvFilename = (now = new Date()) =>
  `tally-class-progress-${day(now.toISOString())}.csv`
