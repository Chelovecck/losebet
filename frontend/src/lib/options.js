export const GAME_OPTIONS = [
  { value: 'cs2', label: 'Counter-Strike 2' },
  { value: 'dota2', label: 'Dota 2' },
  { value: 'valorant', label: 'VALORANT' },
  { value: 'fc', label: 'EA Sports FC' },
  { value: 'brawl', label: 'Brawl Stars' },
  { value: 'other', label: 'Другая игра' },
]

export const FORMAT_OPTIONS = [
  { value: 'single_elimination', label: 'Олимпийская (плей-офф)' },
  { value: 'round_robin', label: 'Круговая' },
]

export const PARTICIPANT_TYPE_OPTIONS = [
  { value: 'team', label: 'Команды' },
  { value: 'solo', label: 'Отдельные игроки' },
]

export const TOURNAMENT_STATUS_OPTIONS = [
  { value: 'draft', label: 'Черновик' },
  { value: 'registration', label: 'Регистрация' },
  { value: 'ongoing', label: 'Идёт' },
  { value: 'completed', label: 'Завершён' },
  { value: 'cancelled', label: 'Отменён' },
]

export const CREATABLE_STATUS_OPTIONS = [
  { value: 'registration', label: 'Регистрация открыта' },
  { value: 'draft', label: 'Черновик (скрыть из регистрации)' },
]

export const REGISTRATION_STATUS_OPTIONS = [
  { value: 'pending', label: 'На рассмотрении' },
  { value: 'approved', label: 'Подтверждена' },
  { value: 'rejected', label: 'Отклонена' },
  { value: 'withdrawn', label: 'Отозвана' },
]

export const MATCH_STATUS_OPTIONS = [
  { value: 'scheduled', label: 'Запланирован' },
  { value: 'live', label: 'В эфире' },
  { value: 'finished', label: 'Завершён' },
  { value: 'bye', label: 'Проход без игры' },
]

export function labelOf(options, value) {
  return options.find((option) => option.value === value)?.label || value || '—'
}

const GAME_SHORT_LABELS = {
  cs2: 'CS2',
  dota2: 'Dota 2',
  valorant: 'VALORANT',
  fc: 'EA FC',
  brawl: 'Brawl Stars',
  other: 'Другая игра',
}

/** Короткое название дисциплины для таблиц («CS2», «Dota 2», «EA FC»). */
export function gameShortLabel(value) {
  return GAME_SHORT_LABELS[value] || value || '—'
}

const FORMAT_SHORT_LABELS = {
  single_elimination: 'Плей-офф',
  round_robin: 'Круговая',
}

/** Короткое название формата для таблиц. */
export function formatShortLabel(value) {
  return FORMAT_SHORT_LABELS[value] || value || '—'
}

const dateTimeFormatter = new Intl.DateTimeFormat('ru-RU', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})

const dateFormatter = new Intl.DateTimeFormat('ru-RU', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
})

const prizeFormatter = new Intl.NumberFormat('ru-RU')

export function formatDateTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return dateTimeFormatter.format(date)
}

/** Короткий формат для таблиц: «21.12, 19:05». */
export function formatShortDateTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return `${pad(date.getDate())}.${pad(date.getMonth() + 1)}, ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return '—'
  return dateFormatter.format(date)
}

export function formatPrize(value) {
  const number = Number(value) || 0
  if (number <= 0) return 'Без призового фонда'
  return `${prizeFormatter.format(number)} ₽`
}

export function formatPrizeShort(value) {
  const number = Number(value) || 0
  if (number <= 0) return '—'
  return `${prizeFormatter.format(number)} ₽`
}

function pad(number) {
  return String(number).padStart(2, '0')
}

/** ISO-дата → значение для <input type="datetime-local"> в локальном времени. */
export function toDateTimeInput(value) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

/** Значение <input type="datetime-local"> → ISO-строка для API (или null). */
export function fromDateTimeInput(value) {
  if (!value) return null
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return null
  return date.toISOString()
}

export function formatHint(format) {
  if (format === 'round_robin') {
    return 'Круговая система: каждый участник играет с каждым по одному разу. Победа приносит 3 очка, поражение — 0. '
      + 'Таблица пересчитывается после каждого матча, а турнир завершается автоматически, когда сыграны все встречи.'
  }
  return 'Олимпийская система (плей-офф): проигравший выбывает, победитель автоматически проходит в следующий раунд. '
    + 'Если участников нечётное число, сетка дополняется проходами без игры (bye), а финал завершает турнир.'
}
