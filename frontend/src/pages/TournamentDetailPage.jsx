import { useCallback, useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import api, { extractError } from '../api/client'
import { RegistrationStatusBadge } from '../components/Badges'
import TournamentBracket from '../components/TournamentBracket'
import TournamentMatches from '../components/TournamentMatches'
import TournamentParticipants from '../components/TournamentParticipants'
import { useAuth } from '../context/AuthContext'
import {
  FORMAT_OPTIONS,
  PARTICIPANT_TYPE_OPTIONS,
  formatDateTime,
  formatHint,
  formatPrizeShort,
  formatShortDateTime,
  labelOf,
} from '../lib/options'

const TAB_KEYS = ['overview', 'participants', 'bracket', 'results']

function RegistrationPanel({ tournament, registrations, myTeams, user, busy, onRegister, onWithdraw }) {
  const [comment, setComment] = useState('')
  const [teamId, setTeamId] = useState('')

  const isTeam = tournament.participant_type === 'team'
  const deadlinePassed = tournament.registration_deadline
    ? new Date(tournament.registration_deadline) < new Date()
    : false
  const open = tournament.status === 'registration' && !deadlinePassed
  const closedReason =
    tournament.status === 'draft'
      ? 'Приём заявок ещё не открыт: организатор готовит турнир.'
      : deadlinePassed
        ? 'Дедлайн регистрации прошёл — новые заявки не принимаются.'
        : ''

  const captainTeams = isTeam ? myTeams.filter((team) => team.captain.id === user.id) : []
  const eligibleTeams = captainTeams.filter((team) => {
    const reg = registrations.find((item) => item.team?.id === team.id)
    return !reg || !['pending', 'approved'].includes(reg.status)
  })
  const selectedTeamId = eligibleTeams.some((team) => String(team.id) === String(teamId))
    ? String(teamId)
    : eligibleTeams[0]
      ? String(eligibleTeams[0].id)
      : ''
  const mySoloReg = !isTeam ? registrations.find((item) => item.kind === 'player' && item.is_mine) : null
  const soloActive = mySoloReg && ['pending', 'approved'].includes(mySoloReg.status)

  async function submitSolo(event) {
    event.preventDefault()
    const ok = await onRegister({ comment: comment.trim() })
    if (ok) setComment('')
  }

  async function submitTeam(event) {
    event.preventDefault()
    if (!selectedTeamId) return
    const ok = await onRegister({ team_id: Number(selectedTeamId), comment: comment.trim() })
    if (ok) setComment('')
  }

  return (
    <section className="card registration-card">
      <div className="card__head">
        <h2 className="card__title">Заявка на участие</h2>
        <span className="chip">{isTeam ? 'Командный турнир' : 'Личный зачёт'}</span>
      </div>

      {closedReason && <p className="muted small registration-card__hint">{closedReason}</p>}

      {!isTeam && (
        <>
          {mySoloReg && (
            <div className={`my-registration ${soloActive ? '' : 'my-registration--muted'}`}>
              <div className="my-registration__info">
                <span className="my-registration__title">{mySoloReg.display_name}</span>
                <span className="muted small">
                  Заявка от {formatDateTime(mySoloReg.created_at)}
                  {mySoloReg.admin_comment ? ` · комментарий организатора: ${mySoloReg.admin_comment}` : ''}
                </span>
              </div>
              <RegistrationStatusBadge value={mySoloReg.status} label={mySoloReg.status_display} />
              {mySoloReg.can_withdraw && (
                <button
                  type="button"
                  className="btn btn--ghost btn--sm"
                  onClick={() => onWithdraw(mySoloReg)}
                  disabled={busy}
                >
                  Отозвать
                </button>
              )}
            </div>
          )}

          {open && !soloActive && (
            <form className="form" onSubmit={submitSolo}>
              <label className="field">
                <span>Комментарий организатору (необязательно)</span>
                <input
                  className="input"
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  placeholder="Например: игровой ник или удобное время матчей"
                  maxLength={300}
                />
              </label>
              <div>
                <button type="submit" className="btn btn--primary" disabled={busy}>
                  {mySoloReg ? 'Подать заявку повторно' : 'Зарегистрироваться'}
                </button>
              </div>
            </form>
          )}
        </>
      )}

      {isTeam && (
        <>
          {captainTeams.length === 0 && (
            <p className="muted">
              Заявить команду может только её капитан. <Link to="/teams">Перейти к командам →</Link>
            </p>
          )}

          {captainTeams.length > 0 && (
            <ul className="team-reg-list">
              {captainTeams.map((team) => {
                const reg = registrations.find((item) => item.team?.id === team.id)
                return (
                  <li key={team.id} className="my-registration">
                    <div className="my-registration__info">
                      <span className="my-registration__title">
                        [{team.tag}] {team.name}
                      </span>
                      <span className="muted small">
                        Состав: {team.members_count} чел.
                        {reg?.admin_comment ? ` · причина отказа: ${reg.admin_comment}` : ''}
                      </span>
                    </div>
                    {reg ? (
                      <RegistrationStatusBadge value={reg.status} label={reg.status_display} />
                    ) : (
                      <span className="chip">Не заявлена</span>
                    )}
                    {reg?.can_withdraw && (
                      <button
                        type="button"
                        className="btn btn--ghost btn--sm"
                        onClick={() => onWithdraw(reg)}
                        disabled={busy}
                      >
                        Отозвать
                      </button>
                    )}
                  </li>
                )
              })}
            </ul>
          )}

          {open && captainTeams.length > 0 && eligibleTeams.length === 0 && (
            <p className="muted small registration-card__hint">Все ваши команды уже подали заявки на этот турнир.</p>
          )}

          {open && eligibleTeams.length > 0 && (
            <form className="form" onSubmit={submitTeam}>
              <div className="form-grid">
                <label className="field">
                  <span>Команда</span>
                  <select
                    className="input"
                    value={selectedTeamId}
                    onChange={(e) => setTeamId(e.target.value)}
                    required
                  >
                    {eligibleTeams.map((team) => (
                      <option key={team.id} value={team.id}>
                        [{team.tag}] {team.name}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  <span>Комментарий (необязательно)</span>
                  <input
                    className="input"
                    value={comment}
                    onChange={(e) => setComment(e.target.value)}
                    placeholder="Состав, контакты капитана…"
                    maxLength={300}
                  />
                </label>
              </div>
              <div>
                <button type="submit" className="btn btn--primary" disabled={busy}>
                  Подать заявку командой
                </button>
              </div>
            </form>
          )}
        </>
      )}
    </section>
  )
}

export default function TournamentDetailPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()

  const [tournament, setTournament] = useState(null)
  const [registrations, setRegistrations] = useState([])
  const [bracket, setBracket] = useState(null)
  const [standings, setStandings] = useState([])
  const [myTeams, setMyTeams] = useState([])
  const [loading, setLoading] = useState(true)
  const [notFound, setNotFound] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const requestedTab = searchParams.get('tab')
  const tab = TAB_KEYS.includes(requestedTab) ? requestedTab : 'overview'

  function selectTab(key) {
    const next = new URLSearchParams(searchParams)
    if (key === 'overview') {
      next.delete('tab')
    } else {
      next.set('tab', key)
    }
    setSearchParams(next, { replace: true })
  }

  const loadAll = useCallback(async () => {
    const [tournamentRes, registrationsRes, bracketRes, teamsRes] = await Promise.all([
      api.get(`/tournaments/${id}/`),
      api.get('/registrations/', { params: { tournament: id, page_size: 200 } }),
      api.get(`/tournaments/${id}/bracket/`),
      api.get('/teams/mine/'),
    ])

    let rows = []
    if (tournamentRes.data.format === 'round_robin') {
      const standingsRes = await api.get(`/tournaments/${id}/standings/`)
      rows = standingsRes.data.rows || []
    }

    setTournament(tournamentRes.data)
    setRegistrations(registrationsRes.data.results || [])
    setBracket(bracketRes.data)
    setStandings(rows)
    setMyTeams(teamsRes.data || [])
    return tournamentRes.data
  }, [id])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setNotFound(false)
    setError('')

    loadAll()
      .catch((err) => {
        if (cancelled) return
        if (err?.response?.status === 404) {
          setNotFound(true)
        } else {
          setError(extractError(err, 'Не удалось загрузить турнир.'))
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [loadAll])

  async function runAction(action, { success, nextTab, confirmText } = {}) {
    if (confirmText && !window.confirm(confirmText)) return
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await api.post(`/tournaments/${id}/${action}/`)
      await loadAll()
      if (nextTab) selectTab(nextTab)
      if (success) setNotice(success)
    } catch (err) {
      setError(extractError(err, 'Не удалось выполнить действие.'))
    } finally {
      setBusy(false)
    }
  }

  async function handleOpenRegistration() {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await api.patch(`/tournaments/${id}/`, { status: 'registration' })
      await loadAll()
      setNotice('Регистрация открыта — участники могут подавать заявки.')
    } catch (err) {
      setError(extractError(err, 'Не удалось открыть регистрацию.'))
    } finally {
      setBusy(false)
    }
  }

  function handleStart() {
    if (tournament.approved_count < 2) {
      setNotice('')
      setError('Для старта нужно минимум 2 подтверждённых участника. Подтвердите заявки в разделе «Участники».')
      selectTab('participants')
      return
    }
    runAction('start', {
      success: 'Турнир стартовал: сетка сформирована автоматически.',
      nextTab: 'bracket',
    })
  }

  function handleResetBracket() {
    runAction('reset-bracket', {
      success: 'Сетка сброшена. Турнир возвращён к этапу регистрации, состав участников сохранён.',
      nextTab: 'participants',
      confirmText: 'Сбросить сетку? Все матчи и результаты будут удалены, турнир вернётся к регистрации.',
    })
  }

  function handleComplete() {
    runAction('complete', { success: 'Турнир завершён.' })
  }

  function handleCancel() {
    runAction('cancel', {
      success: 'Турнир отменён.',
      nextTab: 'overview',
      confirmText: 'Отменить турнир? Это действие нельзя отменить.',
    })
  }

  async function handleRegister(payload) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await api.post(`/tournaments/${id}/register/`, payload)
      await loadAll()
      setNotice('Заявка отправлена. Организатор рассмотрит её в ближайшее время.')
      return true
    } catch (err) {
      setError(extractError(err, 'Не удалось подать заявку.'))
      return false
    } finally {
      setBusy(false)
    }
  }

  async function handleWithdraw(reg) {
    if (!window.confirm(`Отозвать заявку «${reg.display_name}»?`)) return false
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await api.post(`/registrations/${reg.id}/withdraw/`)
      await loadAll()
      setNotice(`Заявка «${reg.display_name}» отозвана.`)
      return true
    } catch (err) {
      setError(extractError(err, 'Не удалось отозвать заявку.'))
      return false
    } finally {
      setBusy(false)
    }
  }

  async function handleApprove(reg) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await api.post(`/registrations/${reg.id}/approve/`)
      await loadAll()
      setNotice(`Участник «${reg.display_name}» подтверждён.`)
      return true
    } catch (err) {
      setError(extractError(err, 'Не удалось подтвердить заявку.'))
      return false
    } finally {
      setBusy(false)
    }
  }

  async function handleReject(reg, adminComment) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await api.post(`/registrations/${reg.id}/reject/`, { admin_comment: adminComment || '' })
      await loadAll()
      setNotice(`Заявка «${reg.display_name}» отклонена.`)
      return true
    } catch (err) {
      setError(extractError(err, 'Не удалось отклонить заявку.'))
      return false
    } finally {
      setBusy(false)
    }
  }

  async function handleSeed(reg, seed) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await api.patch(`/registrations/${reg.id}/`, { seed })
      await loadAll()
      setNotice(
        seed === null
          ? `Посев участника «${reg.display_name}» очищен.`
          : `Участнику «${reg.display_name}» назначен посев № ${seed}.`,
      )
      return true
    } catch (err) {
      setError(extractError(err, 'Не удалось изменить посев.'))
      return false
    } finally {
      setBusy(false)
    }
  }

  async function handleReport(match, score1, score2) {
    if (score1 === '' || score2 === '') {
      setError('Укажите счёт обоих участников.')
      return
    }
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await api.post(`/matches/${match.id}/report/`, {
        score1: Number(score1),
        score2: Number(score2),
      })
      const fresh = await loadAll()
      if (fresh.status === 'completed' && fresh.champion) {
        setNotice(`Матч завершён. Турнир завершён! Победитель — ${fresh.champion.display_name}.`)
      } else {
        setNotice('Результат матча зафиксирован, сетка и таблица пересчитаны.')
      }
    } catch (err) {
      setError(extractError(err, 'Не удалось зафиксировать результат.'))
    } finally {
      setBusy(false)
    }
  }

  async function handleStartMatch(match) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await api.post(`/matches/${match.id}/start/`)
      await loadAll()
      setNotice('Матч переведён в статус «В эфире».')
    } catch (err) {
      setError(extractError(err, 'Не удалось начать матч.'))
    } finally {
      setBusy(false)
    }
  }

  async function handleResetMatch(match) {
    const isElimination = bracket?.format === 'single_elimination'
    const message = isElimination
      ? 'Сбросить результат матча? Результаты зависимых матчей сетки также будут сброшены.'
      : 'Сбросить результат матча?'
    if (!window.confirm(message)) return

    setBusy(true)
    setError('')
    setNotice('')
    try {
      const wasCompleted = tournament.status === 'completed'
      await api.post(`/matches/${match.id}/reset/`)
      await loadAll()
      if (wasCompleted) {
        setNotice(
          bracket?.format === 'round_robin'
            ? 'Результат сброшен. Турнир снова идёт, таблица пересчитана.'
            : 'Результат сброшен. Турнир снова идёт.',
        )
      } else {
        setNotice('Результат матча сброшен.')
      }
    } catch (err) {
      setError(extractError(err, 'Не удалось сбросить результат.'))
    } finally {
      setBusy(false)
    }
  }

  if (loading) {
    return (
      <div className="page-loader">
        <span className="spinner" />
        <span>Загружаем турнир…</span>
      </div>
    )
  }

  if (notFound) {
    return (
      <div className="page-loader">
        <h1>404</h1>
        <p>Турнир не найден.</p>
        <Link to="/tournaments" className="btn btn--primary btn--sm">
          К турнирам
        </Link>
      </div>
    )
  }

  if (!tournament) {
    return (
      <div className="stack">
        <Link to="/tournaments" className="back-link">
          ← Все турниры
        </Link>
        <div className="alert alert--error">{error || 'Не удалось загрузить турнир.'}</div>
      </div>
    )
  }

  const isOrganizer = Boolean(tournament.can_manage)
  const isRoundRobin = tournament.format === 'round_robin'
  const isTeam = tournament.participant_type === 'team'
  const hasBracket = Boolean(bracket && bracket.rounds.length > 0)
  const tabs = [
    { key: 'overview', label: 'Обзор' },
    {
      key: 'participants',
      label: 'Участники',
      count: tournament.approved_count + (isOrganizer ? tournament.pending_count : 0),
    },
    { key: 'bracket', label: isRoundRobin ? 'Таблица и туры' : 'Сетка' },
    { key: 'results', label: 'Результаты' },
  ]

  return (
    <div className="stack">
      <div>
        <Link to="/tournaments" className="back-link">
          ← Все турниры
        </Link>

        <section className="hero">
          <div>
            <div className="hero__eyebrow">
              {tournament.game_display} · {tournament.status_display.toLowerCase()}
            </div>
            <h1 className="hero__title">{tournament.title}</h1>
          </div>
          <dl className="hero__stats">
            <div>
              <dt>Призовой фонд</dt>
              <dd>{formatPrizeShort(tournament.prize_pool)}</dd>
            </div>
            <div>
              <dt>{isTeam ? 'Команд' : 'Игроков'}</dt>
              <dd>
                {tournament.approved_count} из {tournament.max_participants}
              </dd>
            </div>
            <div>
              <dt>Старт</dt>
              <dd>{tournament.starts_at ? formatShortDateTime(tournament.starts_at) : 'Не назначен'}</dd>
            </div>
          </dl>
        </section>
      </div>

      {tournament.champion && (
        <div className="champion-banner">
          <span className="champion-banner__icon" aria-hidden="true">
            🏆
          </span>
          <div className="champion-banner__text">
            <span className="champion-banner__label">Победитель турнира</span>
            <strong className="champion-banner__name">{tournament.champion.display_name}</strong>
          </div>
          {tournament.champion.short_name && (
            <span className="champion-banner__tag">{tournament.champion.short_name}</span>
          )}
        </div>
      )}

      {error && <div className="alert alert--error">{error}</div>}
      {notice && <div className="alert alert--success">{notice}</div>}

      <div className="tournament-bar">
        <div className="tabs" role="tablist">
          {tabs.map((item) => (
            <button
              key={item.key}
              type="button"
              role="tab"
              aria-selected={tab === item.key}
              className={`tab ${tab === item.key ? 'tab--active' : ''}`}
              onClick={() => selectTab(item.key)}
            >
              {item.label}
              {item.count !== undefined && <span className="tab__count">{item.count}</span>}
            </button>
          ))}
        </div>

        {isOrganizer && (
          <div className="head-actions">
            {tournament.can_edit && (
              <Link to={`/tournaments/${id}/edit`} className="btn btn--ghost btn--sm">
                Редактировать
              </Link>
            )}
            {tournament.status === 'draft' && (
              <button type="button" className="btn btn--primary btn--sm" onClick={handleOpenRegistration} disabled={busy}>
                Открыть регистрацию
              </button>
            )}
            {tournament.status === 'registration' && (
              <button type="button" className="btn btn--primary btn--sm" onClick={handleStart} disabled={busy}>
                Стартовать турнир
              </button>
            )}
            {['ongoing', 'completed'].includes(tournament.status) && (
              <button type="button" className="btn btn--ghost btn--sm" onClick={handleResetBracket} disabled={busy}>
                Сбросить сетку
              </button>
            )}
            {tournament.status === 'ongoing' && (
              <button
                type="button"
                className="btn btn--ghost btn--sm"
                onClick={handleComplete}
                disabled={busy || tournament.matches_count !== tournament.finished_matches_count}
                title="Доступно, когда все матчи сыграны"
              >
                Завершить
              </button>
            )}
            {['draft', 'registration', 'ongoing'].includes(tournament.status) && (
              <button
                type="button"
                className="btn btn--ghost btn--sm btn--danger-ghost"
                onClick={handleCancel}
                disabled={busy}
              >
                Отменить турнир
              </button>
            )}
          </div>
        )}
      </div>

      {tab === 'overview' && (
        <div className="detail-grid">
          <div className="stack">
            {['draft', 'registration'].includes(tournament.status) && (
              <RegistrationPanel
                tournament={tournament}
                registrations={registrations}
                myTeams={myTeams}
                user={user}
                busy={busy}
                onRegister={handleRegister}
                onWithdraw={handleWithdraw}
              />
            )}

            {tournament.status === 'cancelled' && (
              <div className="alert alert--error">Турнир отменён организатором.</div>
            )}

            <div className="card">
              <h2 className="card__title">Описание</h2>
              {tournament.description ? (
                <p className="description-text">{tournament.description}</p>
              ) : (
                <p className="muted">Описание турнира не заполнено.</p>
              )}
            </div>

            {tournament.rules && (
              <div className="card">
                <h2 className="card__title">Правила и регламент</h2>
                <p className="description-text">{tournament.rules}</p>
              </div>
            )}
          </div>

          <aside className="stack detail-side">
            <div className="card">
              <h2 className="card__title">Параметры турнира</h2>
              <dl className="meta-list">
                <div>
                  <dt>Дисциплина</dt>
                  <dd>{tournament.game_display}</dd>
                </div>
                <div>
                  <dt>Формат</dt>
                  <dd>{labelOf(FORMAT_OPTIONS, tournament.format)}</dd>
                </div>
                <div>
                  <dt>Участники</dt>
                  <dd>{labelOf(PARTICIPANT_TYPE_OPTIONS, tournament.participant_type)}</dd>
                </div>
                <div>
                  <dt>Заявлено</dt>
                  <dd>
                    {tournament.approved_count} из {tournament.max_participants}
                    {isOrganizer && tournament.pending_count > 0 ? ` (+${tournament.pending_count} ждут)` : ''}
                  </dd>
                </div>
                <div>
                  <dt>Призовой фонд</dt>
                  <dd>{formatPrizeShort(tournament.prize_pool)}</dd>
                </div>
                <div>
                  <dt>Дедлайн регистрации</dt>
                  <dd>{tournament.registration_deadline ? formatDateTime(tournament.registration_deadline) : 'Не задан'}</dd>
                </div>
                <div>
                  <dt>Начало турнира</dt>
                  <dd>{tournament.starts_at ? formatDateTime(tournament.starts_at) : 'Не назначено'}</dd>
                </div>
                {tournament.matches_count > 0 && (
                  <div>
                    <dt>Матчи</dt>
                    <dd>
                      {tournament.finished_matches_count} сыграно из {tournament.matches_count}
                    </dd>
                  </div>
                )}
                <div>
                  <dt>Организатор</dt>
                  <dd>{tournament.created_by?.full_name || tournament.created_by?.username || '—'}</dd>
                </div>
              </dl>
            </div>

            <div className="card card--info">
              <h2 className="card__title">Как устроен формат</h2>
              <p className="muted small">{formatHint(tournament.format)}</p>
            </div>
          </aside>
        </div>
      )}

      {tab === 'participants' && (
        <TournamentParticipants
          tournament={tournament}
          registrations={registrations}
          isOrganizer={isOrganizer}
          busy={busy}
          onApprove={handleApprove}
          onReject={handleReject}
          onSeed={handleSeed}
          onWithdraw={handleWithdraw}
        />
      )}

      {tab === 'bracket' && (
        <>
          {hasBracket ? (
            <TournamentBracket bracket={bracket} standings={standings} />
          ) : (
            <div className="panel">
              <div className="empty-state">
                <h3>{tournament.status === 'cancelled' ? 'Турнир отменён' : 'Сетка ещё не сформирована'}</h3>
                <p>
                  {tournament.status === 'cancelled'
                    ? 'Матчи отменённого турнира недоступны.'
                    : isOrganizer
                      ? 'Подтвердите участников и нажмите «Стартовать турнир» — сетка построится автоматически.'
                      : 'Сетка появится, когда организатор запустит турнир после подтверждения участников.'}
                </p>
                {isOrganizer && tournament.status === 'registration' && (
                  <button
                    type="button"
                    className="btn btn--primary btn--sm"
                    onClick={() => selectTab('participants')}
                  >
                    К заявкам участников
                  </button>
                )}
              </div>
            </div>
          )}
        </>
      )}

      {tab === 'results' && (
        <>
          {hasBracket ? (
            <TournamentMatches
              bracket={bracket}
              isOrganizer={isOrganizer}
              busy={busy}
              onReport={handleReport}
              onReset={handleResetMatch}
              onStartMatch={handleStartMatch}
            />
          ) : (
            <div className="panel">
              <div className="empty-state">
                <h3>Матчей пока нет</h3>
                <p>Результаты появятся здесь после старта турнира и формирования сетки.</p>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
