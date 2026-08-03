const DAY = new Intl.DateTimeFormat('en-ZA', { weekday: 'short' })
const TIME = new Intl.DateTimeFormat('en-ZA', { hour: '2-digit', minute: '2-digit', hour12: false })
const MONTH_YEAR = new Intl.DateTimeFormat('en-ZA', { month: 'long', year: 'numeric' })

export function formatDayTime(isoString) {
  const date = new Date(isoString)
  return `${DAY.format(date)} · ${TIME.format(date)}`
}

export function formatTime(isoString) {
  return TIME.format(new Date(isoString))
}

export function formatMonthYear(isoString) {
  return MONTH_YEAR.format(new Date(isoString))
}

export function initials(displayName) {
  return (displayName ?? '')
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('')
}
