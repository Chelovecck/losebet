import {
  FORMAT_OPTIONS,
  GAME_OPTIONS,
  MATCH_STATUS_OPTIONS,
  PARTICIPANT_TYPE_OPTIONS,
  REGISTRATION_STATUS_OPTIONS,
  TOURNAMENT_STATUS_OPTIONS,
  labelOf,
} from '../lib/options'

const TOURNAMENT_STATUS_CLASS = {
  draft: 'badge--gray',
  registration: 'badge--blue',
  ongoing: 'badge--amber',
  completed: 'badge--green',
  cancelled: 'badge--red',
}

const REGISTRATION_STATUS_CLASS = {
  pending: 'badge--amber',
  approved: 'badge--green',
  rejected: 'badge--red',
  withdrawn: 'badge--gray',
}

const MATCH_STATUS_CLASS = {
  scheduled: 'badge--blue',
  live: 'badge--red',
  finished: 'badge--green',
  bye: 'badge--gray',
}

export function TournamentStatusBadge({ value, label }) {
  return (
    <span className={`badge ${TOURNAMENT_STATUS_CLASS[value] || 'badge--gray'}`}>
      {label || labelOf(TOURNAMENT_STATUS_OPTIONS, value)}
    </span>
  )
}

export function RegistrationStatusBadge({ value, label }) {
  return (
    <span className={`badge ${REGISTRATION_STATUS_CLASS[value] || 'badge--gray'}`}>
      {label || labelOf(REGISTRATION_STATUS_OPTIONS, value)}
    </span>
  )
}

export function MatchStatusBadge({ value, label }) {
  return (
    <span className={`badge ${MATCH_STATUS_CLASS[value] || 'badge--gray'}`}>
      {label || labelOf(MATCH_STATUS_OPTIONS, value)}
    </span>
  )
}

export function GameBadge({ value, label }) {
  return <span className="chip chip--game">{label || labelOf(GAME_OPTIONS, value)}</span>
}

export function FormatChip({ value, label }) {
  return <span className="chip">{label || labelOf(FORMAT_OPTIONS, value)}</span>
}

export function ParticipantTypeChip({ value, label }) {
  return <span className="chip">{label || labelOf(PARTICIPANT_TYPE_OPTIONS, value)}</span>
}
