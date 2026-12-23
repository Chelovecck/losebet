import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import api, { extractError } from '../api/client'
import { TournamentStatusBadge } from '../components/Badges'
import { formatDateTime } from '../lib/options'

export default function DashboardPage() {
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busyId, setBusyId] = useState(null)

  const loadStats = useCallback(async () => {
    const { data } = await api.get('/tournaments/stats/')
    setStats(data)
    return data
  }, [])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    loadStats()
      .catch((err) => {
        if (!cancelled) setError(extractError(err, 'Не удалось загрузить сводку.'))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [loadStats])

  async function handleApprove(reg) {
    setBusyId(reg.id)
    setError('')
    setNotice('')
    try {
      await api.post(`/registrations/${reg.id}/approve/`)
      await loadStats()
      setNotice(`Участник «${reg.display_name}» подтверждён на турнир «${reg.tournament.title}».`)
    } catch (err) {
      setError(extractError(err, 'Не удалось подтвердить заявку.'))
    } finally {
      setBusyId(null)
    }
  }

  if (loading) {
    return (
      <div className="stack">
        <div className="page-head">
          <div>
            <h1>Дашборд организатора</h1>
            <p className="page-head__subtitle">Загружаем сводку…</p>
          </div>
        </div>
        <div className="stats-grid">
          {Array.from({ length: 6 }).map((_, index) => (
            <div key={`stat-skeleton-${index}`} className="skeleton-block" />
          ))}
        </div>
        <div className="skeleton-block" />
      </div>
    )
  }

  if (!stats) {
    return (
      <div className="stack">
        <h1>Дашборд организатора</h1>
        <div className="alert alert--error">{error || 'Не удалось загрузить сводку.'}</div>
      </div>
    )
  }

  return (
    <div className="stack">
      <div className="page-head">
        <div>
          <h1>Дашборд организатора</h1>
          <p className="page-head__subtitle">
            Сводка по турнирам, заявкам и матчам. Здесь же — быстрая модерация новых заявок.
          </p>
        </div>
        <Link to="/tournaments/new" className="btn btn--primary">
          Создать турнир
        </Link>
      </div>

      {error && <div className="alert alert--error">{error}</div>}
      {notice && <div className="alert alert--success">{notice}</div>}

      <div className="stats-grid">
        <Link to="/tournaments" className="stat-card">
          <span className="stat-card__value">{stats.tournaments_total}</span>
          <span className="stat-card__label">Всего турниров</span>
        </Link>
        <Link to="/tournaments?status=registration" className="stat-card">
          <span className="stat-card__value">{stats.registration}</span>
          <span className="stat-card__label">Открыта регистрация</span>
        </Link>
        <Link to="/tournaments?status=ongoing" className="stat-card">
          <span className="stat-card__value">{stats.ongoing}</span>
          <span className="stat-card__label">Идут сейчас</span>
        </Link>
        <Link to="/tournaments?status=completed" className="stat-card">
          <span className="stat-card__value">{stats.completed}</span>
          <span className="stat-card__label">Завершены</span>
        </Link>
        <div className={`stat-card ${stats.pending_registrations > 0 ? 'tone--red' : 'tone--gray'}`}>
          <span className="stat-card__value">{stats.pending_registrations}</span>
          <span className="stat-card__label">Заявок ждут модерации</span>
        </div>
        <div className="stat-card tone--gray">
          <span className="stat-card__value">
            {stats.matches_finished}
            <span className="stat-card__value-total"> / {stats.matches_total}</span>
          </span>
          <span className="stat-card__label">Сыграно матчей</span>
        </div>
      </div>

      <div className="dashboard-grid">
        <section className="panel">
          <h2 className="panel__head">
            Заявки на модерации
            <span className={`badge ${stats.pending.length > 0 ? 'badge--amber' : 'badge--gray'}`}>
              {stats.pending_registrations}
            </span>
          </h2>

          {stats.pending.length === 0 ? (
            <div className="empty-state empty-state--compact">
              <h3>Новых заявок нет</h3>
              <p>Когда участники подадут заявки на турниры с открытой регистрацией, они появятся здесь.</p>
            </div>
          ) : (
            <ul className="mini-list">
              {stats.pending.map((reg) => (
                <li key={reg.id} className="pending-row">
                  <div className="pending-row__info">
                    <Link to={`/tournaments/${reg.tournament.id}?tab=participants`} className="pending-row__name">
                      {reg.display_name}
                    </Link>
                    <span className="muted small">
                      {reg.kind === 'team' ? 'Команда' : 'Игрок'} · {reg.tournament.title} ·{' '}
                      {formatDateTime(reg.created_at)}
                    </span>
                  </div>
                  <div className="pending-row__actions">
                    <button
                      type="button"
                      className="btn btn--primary btn--sm"
                      onClick={() => handleApprove(reg)}
                      disabled={busyId === reg.id}
                    >
                      Подтвердить
                    </button>
                    <Link to={`/tournaments/${reg.tournament.id}?tab=participants`} className="btn btn--ghost btn--sm">
                      Открыть
                    </Link>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="panel">
          <h2 className="panel__head">
            Актуальные турниры
            <Link to="/tournaments" className="link-muted">
              Все турниры →
            </Link>
          </h2>

          {stats.tournaments.length === 0 ? (
            <div className="empty-state empty-state--compact">
              <h3>Турниров пока нет</h3>
              <p>Создайте первый турнир и откройте регистрацию.</p>
              <Link to="/tournaments/new" className="btn btn--primary btn--sm">
                Создать турнир
              </Link>
            </div>
          ) : (
            <ul className="mini-list">
              {stats.tournaments.map((tournament) => (
                <li key={tournament.id}>
                  <Link to={`/tournaments/${tournament.id}`} className="mini-list__row">
                    <span className="mini-list__title">{tournament.title}</span>
                    <span className="muted small">
                      {tournament.approved_count}/{tournament.max_participants}
                    </span>
                    <TournamentStatusBadge value={tournament.status} label={tournament.status_display} />
                  </Link>
                </li>
              ))}
            </ul>
          )}

          <div className="dashboard-teams">
            <span className="muted small">Команд в системе: {stats.teams}</span>
            <Link to="/teams" className="link-muted">
              Перейти к командам →
            </Link>
          </div>
        </section>
      </div>
    </div>
  )
}
