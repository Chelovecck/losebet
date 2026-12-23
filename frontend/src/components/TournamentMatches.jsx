import { useEffect, useState } from 'react'
import { formatDateTime } from '../lib/options'
import { MatchStatusBadge } from './Badges'

function ResultLine({ reg, score, winnerId }) {
  const isWinner = reg && winnerId != null && winnerId === reg.id
  return (
    <div className={`result-line ${isWinner ? 'result-line--winner' : ''} ${!reg ? 'result-line--tbd' : ''}`}>
      <span>{reg ? reg.display_name : 'Ожидается победитель'}</span>
      <strong>{score === null || score === undefined ? '—' : score}</strong>
    </div>
  )
}

function MatchResultCard({ match, isOrganizer, busy, onReport, onReset, onStartMatch }) {
  const [score1, setScore1] = useState(match.score1 ?? '')
  const [score2, setScore2] = useState(match.score2 ?? '')

  useEffect(() => {
    setScore1(match.score1 ?? '')
    setScore2(match.score2 ?? '')
  }, [match.id, match.score1, match.score2, match.status])

  const isBye = match.status === 'bye'
  const isFinished = match.status === 'finished'
  const hasBoth = Boolean(match.participant1 && match.participant2)
  const editable = match.can_report && !isFinished && !isBye && hasBoth

  function handleSubmit(event) {
    event.preventDefault()
    onReport(match, score1, score2)
  }

  return (
    <article className={`result-card ${match.status === 'live' ? 'result-card--live' : ''}`}>
      <div className="result-card__head">
        <span className="result-card__num">Матч {match.position}</span>
        <MatchStatusBadge value={match.status} label={match.status_display} />
        <span className="result-card__meta">
          {isFinished
            ? `Завершён: ${formatDateTime(match.finished_at)}`
            : match.scheduled_at
              ? formatDateTime(match.scheduled_at)
              : ''}
        </span>
      </div>

      {isBye ? (
        <div className="result-lines">
          <div className="result-line result-line--winner">
            <span>{match.participant1?.display_name || match.participant2?.display_name || '—'}</span>
            <span className="match-note">проход без игры</span>
          </div>
        </div>
      ) : editable ? (
        <form className="result-form" onSubmit={handleSubmit}>
          <div className="result-form__row">
            <span className="result-form__name" title={match.participant1?.display_name}>
              {match.participant1?.display_name}
            </span>
            <input
              className="input result-form__score"
              type="number"
              min="0"
              max="99"
              inputMode="numeric"
              value={score1}
              onChange={(e) => setScore1(e.target.value)}
              aria-label="Счёт первого участника"
              required
            />
            <span className="result-form__colon">:</span>
            <input
              className="input result-form__score"
              type="number"
              min="0"
              max="99"
              inputMode="numeric"
              value={score2}
              onChange={(e) => setScore2(e.target.value)}
              aria-label="Счёт второго участника"
              required
            />
            <span className="result-form__name result-form__name--right" title={match.participant2?.display_name}>
              {match.participant2?.display_name}
            </span>
          </div>
          <div className="result-form__actions">
            {match.status === 'scheduled' && (
              <button
                type="button"
                className="btn btn--ghost btn--sm"
                onClick={() => onStartMatch(match)}
                disabled={busy}
              >
                Начать матч
              </button>
            )}
            <button type="submit" className="btn btn--primary btn--sm" disabled={busy}>
              {match.status === 'live' ? 'Зафиксировать результат' : 'Внести результат'}
            </button>
          </div>
        </form>
      ) : (
        <>
          <div className="result-lines">
            <ResultLine reg={match.participant1} score={match.score1} winnerId={match.winner_id} />
            <ResultLine reg={match.participant2} score={match.score2} winnerId={match.winner_id} />
          </div>
          {!hasBoth && <p className="match-note">Участники определятся после предыдущих матчей.</p>}
        </>
      )}

      {isFinished && (
        <div className="result-card__footer">
          <span className="result-card__author">
            {match.reported_by ? `Результат внёс: ${match.reported_by.full_name}` : ''}
          </span>
          {isOrganizer && (
            <button
              type="button"
              className="btn btn--ghost btn--sm"
              onClick={() => onReset(match)}
              disabled={busy}
            >
              Сбросить результат
            </button>
          )}
        </div>
      )}
    </article>
  )
}

export default function TournamentMatches({ bracket, isOrganizer, busy, onReport, onReset, onStartMatch }) {
  return (
    <div className="results-stack">
      {bracket.rounds.map((round) => (
        <section key={round.round_number} className="results-round">
          <h3 className="results-round__title">{round.title}</h3>
          <div className="results-grid">
            {round.matches.map((match) => (
              <MatchResultCard
                key={match.id}
                match={match}
                isOrganizer={isOrganizer}
                busy={busy}
                onReport={onReport}
                onReset={onReset}
                onStartMatch={onStartMatch}
              />
            ))}
          </div>
        </section>
      ))}
    </div>
  )
}
