import { formatDateTime } from '../lib/options'

function Seed({ value }) {
  if (!value) return null
  return (
    <span className="seed-chip" title="Номер посева">
      {value}
    </span>
  )
}

function BracketTeam({ reg, score, winnerId, note }) {
  if (!reg) {
    return (
      <div className="bracket-team bracket-team--empty">
        <span className="bracket-team__name">{note || 'Ожидается победитель'}</span>
      </div>
    )
  }
  const isWinner = winnerId != null && winnerId === reg.id
  const hasScore = score !== null && score !== undefined
  return (
    <div className={`bracket-team ${isWinner ? 'bracket-team--winner' : ''}`}>
      <span className="bracket-team__name">
        <Seed value={reg.seed} />
        <span>{reg.display_name}</span>
      </span>
      <span className={`bracket-team__score ${hasScore ? '' : 'bracket-team__score--empty'}`}>
        {hasScore ? score : '–'}
      </span>
    </div>
  )
}

function BracketMatch({ match }) {
  const isBye = match.status === 'bye'
  const byeReg = match.participant1 || match.participant2

  return (
    <div className={`bracket-match ${match.status === 'live' ? 'bracket-match--live' : ''}`}>
      <div className="bracket-match__meta">
        <span>Матч {match.position}</span>
        {match.status === 'live' ? (
          <span className="live-dot">В эфире</span>
        ) : isBye ? (
          <span>Проход</span>
        ) : match.status === 'finished' ? (
          <span>Завершён</span>
        ) : (
          <span>{match.scheduled_at ? formatDateTime(match.scheduled_at) : 'Не назначено'}</span>
        )}
      </div>

      {isBye ? (
        <>
          <div className="bracket-team bracket-team--winner">
            <span className="bracket-team__name">
              <Seed value={byeReg?.seed} />
              <span>{byeReg?.display_name || 'Проход'}</span>
            </span>
            <span className="bracket-team__note">проход</span>
          </div>
          <div className="bracket-team bracket-team--empty">
            <span className="bracket-team__name">без соперника</span>
          </div>
        </>
      ) : (
        <>
          <BracketTeam
            reg={match.participant1}
            score={match.score1}
            winnerId={match.winner_id}
            note="Проход без игры"
          />
          <BracketTeam
            reg={match.participant2}
            score={match.score2}
            winnerId={match.winner_id}
            note="Проход без игры"
          />
        </>
      )}
    </div>
  )
}

function RoundMatchRow({ match }) {
  const finished = match.status === 'finished'
  const first = match.participant1
  const second = match.participant2
  const firstWon = finished && match.winner_id === first?.id
  const secondWon = finished && match.winner_id === second?.id
  return (
    <div className="round-match">
      <span className={`round-match__side ${firstWon ? 'round-match__side--winner' : ''}`}>
        <Seed value={first?.seed} />
        <span className="round-match__name">{first?.display_name || '—'}</span>
      </span>
      <span className="round-match__score">
        {finished ? `${match.score1} : ${match.score2}` : 'vs'}
      </span>
      <span className={`round-match__side round-match__side--right ${secondWon ? 'round-match__side--winner' : ''}`}>
        <span className="round-match__name">{second?.display_name || '—'}</span>
        <Seed value={second?.seed} />
      </span>
    </div>
  )
}

function StandingsTable({ rows, championId }) {
  if (!rows || rows.length === 0) {
    return (
      <div className="empty-state">
        <h3>Таблица пока пуста</h3>
        <p>Подтверждённые участники появятся в таблице после старта турнира.</p>
      </div>
    )
  }
  return (
    <div className="table-wrap">
      <table className="table table--static">
        <thead>
          <tr>
            <th>Место</th>
            <th>Участник</th>
            <th className="num">И</th>
            <th className="num">В</th>
            <th className="num">П</th>
            <th className="num">Счёт</th>
            <th className="num">±</th>
            <th className="num">Очки</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const isChampion = championId != null && row.registration.id === championId
            return (
              <tr key={row.registration.id} className={row.place === 1 ? 'standings-row--leader' : ''}>
                <td>
                  <span className={`place-badge ${row.place === 1 ? 'place-badge--gold' : ''}`}>
                    {row.place}
                  </span>
                </td>
                <td>
                  <div className="participant-name">
                    <strong>{row.registration.display_name}</strong>
                    <small>
                      {row.registration.short_name}
                      {isChampion ? ' · победитель турнира' : ''}
                    </small>
                  </div>
                </td>
                <td className="num">{row.played}</td>
                <td className="num">{row.wins}</td>
                <td className="num">{row.losses}</td>
                <td className="num">
                  {row.score_for} : {row.score_against}
                </td>
                <td className="num">{row.diff > 0 ? `+${row.diff}` : row.diff}</td>
                <td className="num points">{row.points}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

export default function TournamentBracket({ bracket, standings }) {
  const isRoundRobin = bracket.format === 'round_robin'

  return (
    <div className="stack">
      {isRoundRobin && (
        <section className="stack stack--tight">
          <div className="panel">
            <h2 className="panel__head">
              Турнирная таблица
              <span className="hint">Победа — 3 очка · поражение — 0</span>
            </h2>
            <StandingsTable rows={standings} championId={bracket.champion?.id} />
          </div>
        </section>
      )}

      {isRoundRobin ? (
        <section className="stack stack--tight">
          <div className="panel">
            <h2 className="panel__head">
              Календарь встреч
              <span className="hint">Каждый играет с каждым по одному разу</span>
            </h2>
            <div className="panel__body schedule-grid">
              {bracket.rounds.map((round) => (
                <div key={round.round_number} className="round-card">
                  <h3 className="round-card__title">{round.title}</h3>
                  {round.matches.map((match) => (
                    <RoundMatchRow key={match.id} match={match} />
                  ))}
                </div>
              ))}
            </div>
          </div>
        </section>
      ) : (
        <section className="stack stack--tight">
          <div className="panel">
            <h2 className="panel__head">
              Сетка плей-офф
              <span className="hint">Победитель автоматически проходит в следующий раунд</span>
            </h2>
            <div className="panel__body">
              <div className="bracket">
                {bracket.rounds.map((round) => (
                  <div key={round.round_number} className="bracket__round">
                    <h3 className="bracket__round-title">{round.title}</h3>
                    <div className="bracket__matches">
                      {round.matches.map((match) => (
                        <BracketMatch key={match.id} match={match} />
                      ))}
                    </div>
                  </div>
                ))}
              </div>
              <p className="bracket-note">Победитель матча автоматически проходит в следующий раунд.</p>
            </div>
          </div>
        </section>
      )}
    </div>
  )
}
