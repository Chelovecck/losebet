import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import api, { extractError } from '../api/client'
import { useAuth } from '../context/AuthContext'
import {
  FORMAT_OPTIONS,
  GAME_OPTIONS,
  PARTICIPANT_TYPE_OPTIONS,
  TOURNAMENT_STATUS_OPTIONS,
  formatPrizeShort,
  formatShortDateTime,
  formatShortLabel,
  gameShortLabel,
} from '../lib/options'

const PAGE_SIZE = 12
const FILTER_KEYS = ['search', 'status', 'format', 'participant_type', 'game']

const GROUPS = [
  { key: 'ongoing', title: 'Идут сейчас', accent: true },
  { key: 'registration', title: 'Открыта регистрация' },
  { key: 'draft', title: 'Черновики' },
  { key: 'completed', title: 'Завершены' },
  { key: 'cancelled', title: 'Отменены' },
]

function TournamentTable({ items, isStaff }) {
  return (
    <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th>Игра</th>
            <th>Турнир</th>
            <th>Формат</th>
            <th>Участники</th>
            <th className="num">Призовой фонд</th>
            <th className="num">Старт</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => (
            <tr key={item.id}>
              <td className="cell-game">{gameShortLabel(item.game)}</td>
              <td>
                <Link to={`/tournaments/${item.id}`} className="table__title">
                  {item.title}
                </Link>
              </td>
              <td>{formatShortLabel(item.format)}</td>
              <td>
                {item.approved_count} / {item.max_participants}{' '}
                {item.participant_type === 'team' ? 'команд' : 'игроков'}
                {isStaff && item.pending_count > 0 && (
                  <span className="pending-accent"> +{item.pending_count} ждёт</span>
                )}
              </td>
              <td className="num">{formatPrizeShort(item.prize_pool)}</td>
              <td className="num">{item.starts_at ? formatShortDateTime(item.starts_at) : '—'}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function TournamentsPage() {
  const { isStaff } = useAuth()
  const [params, setParams] = useSearchParams()

  const [data, setData] = useState({ count: 0, results: [] })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [searchInput, setSearchInput] = useState(params.get('search') || '')
  const [aside, setAside] = useState({ matches: [], tournaments: [], pending: [] })
  const [busyId, setBusyId] = useState(null)

  const page = Math.max(1, Number(params.get('page') || 1))
  const totalPages = Math.max(1, Math.ceil(data.count / PAGE_SIZE))
  const hasFilters = FILTER_KEYS.some((key) => params.get(key))

  function setFilter(key, value) {
    const next = new URLSearchParams(params)
    if (value) {
      next.set(key, value)
    } else {
      next.delete(key)
    }
    if (key !== 'page') {
      next.delete('page')
    }
    setParams(next)
  }

  function reloadList() {
    setParams(new URLSearchParams(params))
  }

  function resetFilters() {
    setSearchInput('')
    setParams({})
  }

  // Поиск с задержкой, чтобы не дёргать API на каждое нажатие
  useEffect(() => {
    const current = params.get('search') || ''
    if (searchInput === current) return undefined
    const timer = setTimeout(() => {
      setFilter('search', searchInput.trim())
    }, 350)
    return () => clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchInput, params])

  useEffect(() => {
    const controller = new AbortController()
    const query = Object.fromEntries(params.entries())
    query.page_size = String(PAGE_SIZE)

    setLoading(true)
    setError('')

    api
      .get('/tournaments/', { params: query, signal: controller.signal })
      .then(({ data: payload }) => setData(payload))
      .catch((err) => {
        if (err.code !== 'ERR_CANCELED') {
          setError(extractError(err, 'Не удалось загрузить список турниров.'))
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false)
      })

    return () => controller.abort()
  }, [params])

  // Боковая сводка: ближайшие матчи и заявки на модерации
  useEffect(() => {
    let cancelled = false

    async function loadAside() {
      try {
        const requests = [
          api.get('/matches/', { params: { page_size: 200 } }),
          api.get('/tournaments/', { params: { page_size: 100 } }),
        ]
        if (isStaff) {
          requests.push(api.get('/registrations/', { params: { status: 'pending', page_size: 10 } }))
        }
        const [matchesRes, tournamentsRes, pendingRes] = await Promise.all(requests)
        if (cancelled) return
        setAside({
          matches: matchesRes.data.results || [],
          tournaments: tournamentsRes.data.results || [],
          pending: pendingRes ? pendingRes.data.results || [] : [],
        })
      } catch {
        // Сводка не критична для страницы
      }
    }

    loadAside()
    return () => {
      cancelled = true
    }
  }, [isStaff])

  const upcoming = useMemo(() => {
    const info = new Map(aside.tournaments.map((item) => [item.id, item]))
    return aside.matches
      .filter((match) => match.status === 'scheduled' && match.participant1 && match.participant2)
      .sort((a, b) => {
        const left = a.scheduled_at ? new Date(a.scheduled_at).getTime() : Number.MAX_SAFE_INTEGER
        const right = b.scheduled_at ? new Date(b.scheduled_at).getTime() : Number.MAX_SAFE_INTEGER
        return left - right
      })
      .slice(0, 3)
      .map((match) => {
        const tournament = info.get(match.tournament)
        const round =
          tournament?.format === 'round_robin'
            ? `тур ${match.round_number}`
            : `раунд ${match.round_number}`
        return {
          ...match,
          meta: `${tournament?.title || 'Турнир'} · ${round}`,
        }
      })
  }, [aside])

  async function handleApprove(reg) {
    setBusyId(reg.id)
    setError('')
    setNotice('')
    try {
      await api.post(`/registrations/${reg.id}/approve/`)
      setAside((prev) => ({ ...prev, pending: prev.pending.filter((item) => item.id !== reg.id) }))
      setNotice(`Участник «${reg.display_name}» подтверждён.`)
      reloadList()
    } catch (err) {
      setError(extractError(err, 'Не удалось подтвердить заявку.'))
    } finally {
      setBusyId(null)
    }
  }

  async function handleReject(reg) {
    setBusyId(reg.id)
    setError('')
    setNotice('')
    try {
      await api.post(`/registrations/${reg.id}/reject/`, { admin_comment: '' })
      setAside((prev) => ({ ...prev, pending: prev.pending.filter((item) => item.id !== reg.id) }))
      setNotice(`Заявка «${reg.display_name}» отклонена.`)
      reloadList()
    } catch (err) {
      setError(extractError(err, 'Не удалось отклонить заявку.'))
    } finally {
      setBusyId(null)
    }
  }

  const pages = []
  const startPage = Math.max(1, Math.min(page - 2, totalPages - 4))
  for (let i = startPage; i <= Math.min(totalPages, startPage + 4); i += 1) {
    pages.push(i)
  }

  const sections = GROUPS.map((group) => ({
    ...group,
    items: data.results.filter((item) => item.status === group.key),
  })).filter((group) => group.items.length > 0)

  return (
    <div className="listing">
      <main className="listing__main">
        <div className="listing__head">
          <h1>Турниры</h1>
          {isStaff && (
            <Link to="/tournaments/new" className="btn btn--primary">
              Создать турнир
            </Link>
          )}
        </div>

        <div className="toolbar">
          <input
            type="search"
            className="input toolbar__search"
            aria-label="Поиск турнира"
            placeholder="Поиск по названию"
            value={searchInput}
            onChange={(e) => setSearchInput(e.target.value)}
          />

          <select
            className="input"
            aria-label="Дисциплина"
            value={params.get('game') || ''}
            onChange={(e) => setFilter('game', e.target.value)}
          >
            <option value="">Все игры</option>
            {GAME_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>

          <select
            className="input"
            aria-label="Статус"
            value={params.get('status') || ''}
            onChange={(e) => setFilter('status', e.target.value)}
          >
            <option value="">Любой статус</option>
            {TOURNAMENT_STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>

          <select
            className="input"
            aria-label="Формат"
            value={params.get('format') || ''}
            onChange={(e) => setFilter('format', e.target.value)}
          >
            <option value="">Любой формат</option>
            {FORMAT_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>

          <select
            className="input"
            aria-label="Участники"
            value={params.get('participant_type') || ''}
            onChange={(e) => setFilter('participant_type', e.target.value)}
          >
            <option value="">Команды и игроки</option>
            {PARTICIPANT_TYPE_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>

          {hasFilters && (
            <button type="button" className="btn btn--ghost btn--sm" onClick={resetFilters}>
              Сбросить
            </button>
          )}
        </div>

        {error && <div className="alert alert--error">{error}</div>}
        {notice && <div className="alert alert--success">{notice}</div>}

        {loading && (
          <div className="panel">
            <h2 className="panel__head">Загрузка турниров…</h2>
            <div className="panel__body skeleton-list">
              {Array.from({ length: 5 }).map((_, index) => (
                <span key={`skeleton-${index}`} className="skeleton-line" />
              ))}
            </div>
          </div>
        )}

        {!loading &&
          sections.map((section) => (
            <section key={section.key} className="panel">
              <h2 className={`panel__head ${section.accent ? 'panel__head--accent' : ''}`}>
                {section.title}
              </h2>
              <TournamentTable items={section.items} isStaff={isStaff} />
            </section>
          ))}

        {!loading && sections.length === 0 && (
          <div className="panel">
            <div className="empty-state">
              <h3>Турниров не найдено</h3>
              <p>Измените фильтры или создайте новый турнир.</p>
              {isStaff && (
                <Link to="/tournaments/new" className="btn btn--primary btn--sm">
                  Создать турнир
                </Link>
              )}
            </div>
          </div>
        )}

        {totalPages > 1 && (
          <div className="pagination">
            <button
              type="button"
              className="btn btn--ghost btn--sm"
              disabled={page <= 1}
              onClick={() => setFilter('page', String(page - 1))}
            >
              ← Назад
            </button>

            <div className="pagination__pages">
              {pages.map((number) => (
                <button
                  key={number}
                  type="button"
                  className={`page-chip ${number === page ? 'page-chip--active' : ''}`}
                  onClick={() => setFilter('page', String(number))}
                >
                  {number}
                </button>
              ))}
            </div>

            <button
              type="button"
              className="btn btn--ghost btn--sm"
              disabled={page >= totalPages}
              onClick={() => setFilter('page', String(page + 1))}
            >
              Вперёд →
            </button>
          </div>
        )}
      </main>

      <aside className="listing__aside">
        <section className="panel">
          <h2 className="panel__head">Ближайшие матчи</h2>
          {upcoming.length === 0 ? (
            <div className="aside-item">
              <span className="aside-item__meta">Запланированных матчей нет.</span>
            </div>
          ) : (
            upcoming.map((match) => (
              <div key={match.id} className="aside-item">
                <div className="aside-item__meta">
                  {match.meta}
                  {match.scheduled_at ? ` · ${formatShortDateTime(match.scheduled_at)}` : ' · время не назначено'}
                </div>
                <div className="aside-item__title">
                  {match.participant1.display_name} <span className="vs">vs</span>{' '}
                  {match.participant2.display_name}
                </div>
              </div>
            ))
          )}
        </section>

        {isStaff && (
          <section className="panel">
            <h2 className="panel__head">Заявки на модерации: {aside.pending.length}</h2>
            {aside.pending.length === 0 ? (
              <div className="aside-item">
                <span className="aside-item__meta">Новых заявок нет.</span>
              </div>
            ) : (
              aside.pending.slice(0, 3).map((reg) => (
                <div key={reg.id} className="aside-item">
                  <div className="aside-item__title">{reg.display_name}</div>
                  <div className="aside-item__meta">
                    {reg.tournament.title} · {formatShortDateTime(reg.created_at)}
                  </div>
                  <div className="aside-item__actions">
                    <button
                      type="button"
                      className="btn btn--primary btn--sm"
                      onClick={() => handleApprove(reg)}
                      disabled={busyId === reg.id}
                    >
                      Принять
                    </button>
                    <button
                      type="button"
                      className="btn btn--ghost btn--sm"
                      onClick={() => handleReject(reg)}
                      disabled={busyId === reg.id}
                    >
                      Отклонить
                    </button>
                  </div>
                </div>
              ))
            )}
          </section>
        )}
      </aside>
    </div>
  )
}
