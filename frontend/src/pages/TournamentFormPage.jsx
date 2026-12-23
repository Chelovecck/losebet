import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import api, { extractError } from '../api/client'
import {
  CREATABLE_STATUS_OPTIONS,
  FORMAT_OPTIONS,
  GAME_OPTIONS,
  PARTICIPANT_TYPE_OPTIONS,
  formatHint,
  fromDateTimeInput,
  toDateTimeInput,
} from '../lib/options'

const EMPTY_FORM = {
  title: '',
  game: 'cs2',
  format: 'single_elimination',
  participant_type: 'team',
  status: 'registration',
  max_participants: '8',
  prize_pool: '0',
  registration_deadline: '',
  starts_at: '',
  description: '',
  rules: '',
}

export default function TournamentFormPage() {
  const { id } = useParams()
  const isEdit = Boolean(id)
  const navigate = useNavigate()

  const [form, setForm] = useState(EMPTY_FORM)
  const [existing, setExisting] = useState(null)
  const [loading, setLoading] = useState(isEdit)
  const [loadError, setLoadError] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  useEffect(() => {
    if (!isEdit) return undefined
    let cancelled = false
    setLoading(true)
    setLoadError('')

    api
      .get(`/tournaments/${id}/`)
      .then(({ data }) => {
        if (cancelled) return
        setExisting(data)
        setForm({
          title: data.title || '',
          game: data.game,
          format: data.format,
          participant_type: data.participant_type,
          status: data.status,
          max_participants: String(data.max_participants ?? 8),
          prize_pool: String(data.prize_pool ?? 0),
          registration_deadline: toDateTimeInput(data.registration_deadline),
          starts_at: toDateTimeInput(data.starts_at),
          description: data.description || '',
          rules: data.rules || '',
        })
      })
      .catch((err) => {
        if (!cancelled) setLoadError(extractError(err, 'Не удалось загрузить турнир.'))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [id, isEdit])

  function update(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')

    const maxParticipants = Number(form.max_participants)
    if (!Number.isInteger(maxParticipants) || maxParticipants < 2 || maxParticipants > 64) {
      setError('Максимум участников — целое число от 2 до 64.')
      return
    }

    const payload = {
      title: form.title.trim(),
      game: form.game,
      format: form.format,
      participant_type: form.participant_type,
      max_participants: maxParticipants,
      prize_pool: Math.max(0, Number(form.prize_pool) || 0),
      registration_deadline: fromDateTimeInput(form.registration_deadline),
      starts_at: fromDateTimeInput(form.starts_at),
      description: form.description.trim(),
      rules: form.rules.trim(),
    }
    if (!isEdit) {
      payload.status = form.status
    }

    setSubmitting(true)
    try {
      if (isEdit) {
        await api.patch(`/tournaments/${id}/`, payload)
        navigate(`/tournaments/${id}`, { replace: true })
      } else {
        const { data } = await api.post('/tournaments/', payload)
        navigate(`/tournaments/${data.id}`, { replace: true })
      }
    } catch (err) {
      setError(extractError(err, 'Не удалось сохранить турнир.'))
    } finally {
      setSubmitting(false)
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

  if (loadError) {
    return (
      <div className="stack stack--narrow">
        <Link to="/tournaments" className="back-link">
          ← Все турниры
        </Link>
        <div className="alert alert--error">{loadError}</div>
      </div>
    )
  }

  if (isEdit && existing && !existing.can_edit) {
    return (
      <div className="stack stack--narrow">
        <Link to={`/tournaments/${id}`} className="back-link">
          ← К турниру
        </Link>
        <div className="alert alert--error">
          Турнир уже стартовал или завершён — редактировать его параметры нельзя. Чтобы изменить сетку,
          сбросьте её на странице турнира.
        </div>
      </div>
    )
  }

  const hasRegistrations = Boolean(existing && existing.approved_count + existing.pending_count > 0)

  return (
    <div className="stack stack--narrow">
      <div className="page-head">
        <div>
          <Link to={isEdit ? `/tournaments/${id}` : '/tournaments'} className="back-link">
            {isEdit ? '← К турниру' : '← Все турниры'}
          </Link>
          <h1>{isEdit ? 'Редактирование турнира' : 'Новый турнир'}</h1>
          <p className="page-head__subtitle">
            {isEdit
              ? 'Параметры можно менять до старта турнира.'
              : 'Заполните параметры — после создания откроется приём заявок.'}
          </p>
        </div>
      </div>

      {error && <div className="alert alert--error">{error}</div>}

      <form className="panel form form--padded" onSubmit={handleSubmit}>
        <label className="field">
          <span>Название турнира *</span>
          <input
            className="input"
            placeholder="Например: CS2: Кубок университета"
            value={form.title}
            onChange={(e) => update('title', e.target.value)}
            maxLength={140}
            required
            autoFocus
          />
        </label>

        <div className="form-grid">
          <label className="field">
            <span>Дисциплина</span>
            <select className="input" value={form.game} onChange={(e) => update('game', e.target.value)}>
              {GAME_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>

          <label className="field">
            <span>Тип участников</span>
            <select
              className="input"
              value={form.participant_type}
              onChange={(e) => update('participant_type', e.target.value)}
              disabled={hasRegistrations}
            >
              {PARTICIPANT_TYPE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
            {hasRegistrations && <small className="field__hint">Нельзя менять: уже есть заявки.</small>}
          </label>

          <label className="field">
            <span>Формат сетки</span>
            <select className="input" value={form.format} onChange={(e) => update('format', e.target.value)}>
              {FORMAT_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
            <small className="field__hint">{formatHint(form.format)}</small>
          </label>

          {!isEdit && (
            <label className="field">
              <span>Статус после создания</span>
              <select className="input" value={form.status} onChange={(e) => update('status', e.target.value)}>
                {CREATABLE_STATUS_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </label>
          )}

          <label className="field">
            <span>Максимум участников *</span>
            <input
              className="input"
              type="number"
              min="2"
              max="64"
              value={form.max_participants}
              onChange={(e) => update('max_participants', e.target.value)}
              required
            />
            <small className="field__hint">От 2 до 64 команд или игроков.</small>
          </label>

          <label className="field">
            <span>Призовой фонд, ₽</span>
            <input
              className="input"
              type="number"
              min="0"
              step="1000"
              value={form.prize_pool}
              onChange={(e) => update('prize_pool', e.target.value)}
            />
          </label>

          <label className="field">
            <span>Дедлайн регистрации</span>
            <input
              className="input"
              type="datetime-local"
              value={form.registration_deadline}
              onChange={(e) => update('registration_deadline', e.target.value)}
            />
            <small className="field__hint">После этого времени заявки не принимаются.</small>
          </label>

          <label className="field">
            <span>Дата и время начала</span>
            <input
              className="input"
              type="datetime-local"
              value={form.starts_at}
              onChange={(e) => update('starts_at', e.target.value)}
            />
            <small className="field__hint">Должно быть позже дедлайна регистрации.</small>
          </label>
        </div>

        <label className="field">
          <span>Описание</span>
          <textarea
            className="input textarea"
            rows={4}
            placeholder="Кратко о турнире: для кого он, призовой фонд, расписание…"
            value={form.description}
            onChange={(e) => update('description', e.target.value)}
          />
        </label>

        <label className="field">
          <span>Правила и регламент</span>
          <textarea
            className="input textarea"
            rows={5}
            placeholder="Формат матчей, длительность, порядок определения победителя при равенстве очков…"
            value={form.rules}
            onChange={(e) => update('rules', e.target.value)}
          />
        </label>

        <div className="form-actions">
          <Link to={isEdit ? `/tournaments/${id}` : '/tournaments'} className="btn btn--ghost">
            Отмена
          </Link>
          <button type="submit" className="btn btn--primary" disabled={submitting}>
            {submitting ? 'Сохраняем…' : isEdit ? 'Сохранить изменения' : 'Создать турнир'}
          </button>
        </div>
      </form>
    </div>
  )
}
