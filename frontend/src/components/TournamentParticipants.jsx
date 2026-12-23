import { useEffect, useState } from 'react'
import { formatDateTime } from '../lib/options'
import { RegistrationStatusBadge } from './Badges'

function SeedCell({ registration, busy, onSeed }) {
  const [value, setValue] = useState(registration.seed ?? '')

  useEffect(() => {
    setValue(registration.seed ?? '')
  }, [registration.seed])

  function handleSubmit(event) {
    event.preventDefault()
    onSeed(registration, value === '' ? null : Number(value))
  }

  const unchanged = String(value) === String(registration.seed ?? '')

  return (
    <form className="seed-form" onSubmit={handleSubmit}>
      <input
        className="input input--sm seed-input"
        type="number"
        min="1"
        max="999"
        placeholder="—"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        aria-label={`Посев участника ${registration.display_name}`}
      />
      <button type="submit" className="btn btn--ghost btn--sm" disabled={busy || unchanged}>
        ОК
      </button>
    </form>
  )
}

function participantHint(reg) {
  if (reg.kind === 'team') {
    return `Тег ${reg.team?.tag || '—'} · капитан ${reg.team?.captain_name || '—'}`
  }
  const fullName = reg.player?.full_name
  const username = reg.player?.username
  if (fullName && username && fullName !== username) {
    return `${fullName} · @${username}`
  }
  return `@${username || '—'}`
}

export default function TournamentParticipants({
  tournament,
  registrations,
  isOrganizer,
  busy,
  onApprove,
  onReject,
  onSeed,
  onWithdraw,
}) {
  const [rejectingId, setRejectingId] = useState(null)
  const [rejectComment, setRejectComment] = useState('')

  const approved = registrations
    .filter((reg) => reg.status === 'approved')
    .sort((a, b) => (a.seed ?? 9999) - (b.seed ?? 9999) || a.id - b.id)
  const pending = registrations.filter((reg) => reg.status === 'pending')
  const archived = registrations.filter((reg) => reg.status === 'rejected' || reg.status === 'withdrawn')
  const registrationOpen = tournament.status === 'registration'

  async function handleReject(event, reg) {
    event.preventDefault()
    const ok = await onReject(reg, rejectComment)
    if (ok) {
      setRejectingId(null)
      setRejectComment('')
    }
  }

  return (
    <div className="stack">
      {isOrganizer && registrationOpen && (
        <section className="panel">
          <h2 className="panel__head">
            Заявки на рассмотрении
            <span className="badge badge--amber">{pending.length}</span>
          </h2>

          {pending.length === 0 ? (
            <div className="panel__body">
              <p className="muted">Новых заявок нет.</p>
            </div>
          ) : (
            <div className="panel__body">
              <div className="request-list">
                {pending.map((reg) => (
                  <div key={reg.id} className="request-row">
                    <div className="request-row__head">
                      <div className="request-row__who">
                        <span className="request-row__name">{reg.display_name}</span>
                        <span className="request-row__meta">
                          {reg.kind === 'team' ? 'Команда' : 'Игрок'} · {participantHint(reg)} · заявка от{' '}
                          {formatDateTime(reg.created_at)}
                        </span>
                      </div>
                      <div className="request-row__actions">
                        <button
                          type="button"
                          className="btn btn--primary btn--sm"
                          onClick={() => onApprove(reg)}
                          disabled={busy}
                        >
                          Подтвердить
                        </button>
                        <button
                          type="button"
                          className="btn btn--ghost btn--sm"
                          onClick={() => {
                            setRejectingId(rejectingId === reg.id ? null : reg.id)
                            setRejectComment('')
                          }}
                          disabled={busy}
                        >
                          {rejectingId === reg.id ? 'Отмена' : 'Отклонить'}
                        </button>
                      </div>
                    </div>

                    {reg.comment && (
                      <p className="request-row__comment">Комментарий участника: {reg.comment}</p>
                    )}

                    {rejectingId === reg.id && (
                      <form className="reject-form" onSubmit={(event) => handleReject(event, reg)}>
                        <input
                          className="input"
                          placeholder="Причина отклонения (необязательно)"
                          value={rejectComment}
                          onChange={(e) => setRejectComment(e.target.value)}
                        />
                        <button type="submit" className="btn btn--danger btn--sm" disabled={busy}>
                          Отклонить заявку
                        </button>
                      </form>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      <section className="panel">
        <h2 className="panel__head">
          Подтверждённые участники
          <span className="hint">
            {approved.length} из {tournament.max_participants}
          </span>
        </h2>

        {approved.length === 0 ? (
          <div className="empty-state">
            <h3>Пока никого</h3>
            <p>Подтверждённые заявки появятся в этом списке.</p>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="table table--static">
              <thead>
                <tr>
                  <th>{isOrganizer && registrationOpen ? 'Посев' : '№'}</th>
                  <th>Участник</th>
                  <th>Тип</th>
                  <th>Заявка</th>
                  {isOrganizer && <th />}
                </tr>
              </thead>
              <tbody>
                {approved.map((reg, index) => (
                  <tr key={reg.id}>
                    <td>
                      {isOrganizer && registrationOpen ? (
                        <SeedCell registration={reg} busy={busy} onSeed={onSeed} />
                      ) : (
                        <span className={`place-badge ${index === 0 ? 'place-badge--gold' : ''}`}>
                          {reg.seed ?? index + 1}
                        </span>
                      )}
                    </td>
                    <td>
                      <div className="participant-name">
                        <strong>{reg.display_name}</strong>
                        <small>{participantHint(reg)}</small>
                      </div>
                    </td>
                    <td>{reg.kind === 'team' ? 'Команда' : 'Игрок'}</td>
                    <td className="table__date">{formatDateTime(reg.created_at)}</td>
                    {isOrganizer && (
                      <td className="table__actions">
                        {reg.can_withdraw && (
                          <button
                            type="button"
                            className="btn btn--ghost btn--sm"
                            onClick={() => onWithdraw(reg)}
                            disabled={busy}
                          >
                            Снять
                          </button>
                        )}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {isOrganizer && archived.length > 0 && (
        <section className="panel">
          <h2 className="panel__head">Отклонённые и отозванные заявки</h2>
          <div className="panel__body">
            <ul className="archive-list">
              {archived.map((reg) => (
                <li key={reg.id}>
                  <div className="archive-list__row">
                    <span className="archive-list__name">{reg.display_name}</span>
                    <RegistrationStatusBadge value={reg.status} label={reg.status_display} />
                    <span className="archive-list__date">
                      {formatDateTime(reg.reviewed_at || reg.created_at)}
                    </span>
                  </div>
                  {reg.admin_comment && (
                    <span className="archive-list__comment">Комментарий: {reg.admin_comment}</span>
                  )}
                </li>
              ))}
            </ul>
          </div>
        </section>
      )}
    </div>
  )
}
