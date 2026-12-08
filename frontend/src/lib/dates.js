// "Last practised today / yesterday / 3 days ago", for teachers and parents.
import { t } from './i18n.js'

const DAY = 24 * 60 * 60 * 1000

export function lastPractised(iso, now = new Date()) {
  if (!iso) return t('dates.never')
  const then = new Date(iso)
  const days = Math.round((startOfDay(now) - startOfDay(then)) / DAY)
  if (days <= 0) return t('dates.today')
  if (days === 1) return t('dates.yesterday')
  return t('dates.daysAgo', { days })
}

function startOfDay(date) {
  return new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime()
}
