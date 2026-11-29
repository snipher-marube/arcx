// "Last practised today / yesterday / 3 days ago", for teachers and parents.

const DAY = 24 * 60 * 60 * 1000

export function lastPractised(iso, now = new Date()) {
  if (!iso) return 'Not practised yet.'
  const then = new Date(iso)
  const days = Math.round((startOfDay(now) - startOfDay(then)) / DAY)
  if (days <= 0) return 'Last practised today.'
  if (days === 1) return 'Last practised yesterday.'
  return `Last practised ${days} days ago.`
}

function startOfDay(date) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()
}
