import { useEffect, useMemo, useState } from 'react'
import api, { extractError } from '../api/client'
import { useAuth } from '../context/AuthContext'

const EMPTY_FORM = { name: '', tag: '', description: '' }

function playersWord(count) {
  const mod10 = count % 10
  const mod100 = count % 100
  if (mod10 === 1 && mod100 !== 11) return 'игрок'
  if (mod10 >= 2 && mod10 <= 4 && (mod100 < 12 || mod100 > 14)) return 'игрока'
  return 'игроков'
}

function TeamCard({ team, users, busy, onAddMember, onRemoveMember, onDelete, onRename }) {
  const [userId, setUserId] = useState('')
  const [inGameName, setInGameName] = useState('')
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState({ name: team.name, tag: team.tag, description: team.description || '' })

  const memberIds = new Set(team.members.map((member) => member.user.id))
  const candidates = users.filter((user) => !memberIds.has(user.id))
  const selectedUserId = candidates.some((user) => String(user.id) === String(userId))
    ? String(userId)
    : candidates[0]
      ? String(candidates[0].id)
      : ''

  async function handleAdd(event) {
    event.preventDefault()
    if (!selectedUserId) return
    const ok = await onAddMember(team, {
      user_id: Number(selectedUserId),
      in_game_name: inGameName.trim(),
    })
    if (ok) setInGameName('')
  }

  async function handleRename(event) {
    event.preventDefault()
    const ok = await onRename(team, {
      name: draft.name.trim(),
      tag: draft.tag.trim(),
      description: draft.description.trim(),
    })
    if (ok) setEditing(false)
  }

  function startEditing() {
    setDraft({ name: team.name, tag: team.tag, description: team.description || '' })
    setEditing(true)
  }

  return (
    <article className="team-card">
      <div className="team-card__head">
        <div>
          <h2 className="team-card__name">{team.name}</h2>
          <div className="team-card__meta">
            {team.tag} · {team.members_count} {playersWord(team.members_count)}
          </div>
        </div>
        <div className="team-card__actions">
          {team.can_manage && !editing && (
            <button type="button" className="btn btn--ghost btn--sm" onClick={startEditing} disabled={busy}>
              Изменить
            </button>
          )}
          {team.can_manage && (
            <button
              type="button"
              className="btn btn--ghost btn--sm btn--danger-ghost"
              onClick={() => onDelete(team)}
              disabled={busy}
            >
              Удалить
            </button>
          )}
        </div>
      </div>

      {team.description && !editing && <p className="team-card__desc">{team.description}</p>}

      {editing && (
        <form className="team-edit-form" onSubmit={handleRename}>
          <div className="form-grid">
            <label className="field">
              <span>Название</span>
              <input
                className="input"
                value={draft.name}
                onChange={(e) => setDraft((prev) => ({ ...prev, name: e.target.value }))}
                maxLength={80}
                required
              />
            </label>
            <label className="field">
              <span>Тег</span>
              <input
                className="input"
                value={draft.tag}
                onChange={(e) => setDraft((prev) => ({ ...prev, tag: e.target.value.toUpperCase() }))}
                maxLength={12}
                required
              />
            </label>
          </div>
          <label className="field">
            <span>Описание</span>
            <input
              className="input"
              value={draft.description}
              onChange={(e) => setDraft((prev) => ({ ...prev, description: e.target.value }))}
              maxLength={300}
            />
          </label>
          <div className="team-edit-form__actions">
            <button type="button" className="btn btn--ghost btn--sm" onClick={() => setEditing(false)}>
              Отмена
            </button>
            <button type="submit" className="btn btn--primary btn--sm" disabled={busy}>
              Сохранить
            </button>
          </div>
        </form>
      )}

      <ul className="roster">
        {team.members.map((member) => (
          <li key={member.id} className="roster__row">
            <div className="roster__info">
              <div className="roster__nick">{member.in_game_name}</div>
              <div className="roster__real">
                {member.user.full_name || member.user.username} · @{member.user.username}
              </div>
            </div>
            <span className={`roster__role ${member.role === 'captain' ? '' : 'roster__role--player'}`}>
              {member.role === 'captain' ? 'капитан' : 'игрок'}
            </span>
            {team.can_manage && member.user.id !== team.captain.id && (
              <button
                type="button"
                className="roster__remove"
                title="Исключить из команды"
                onClick={() => onRemoveMember(team, member)}
                disabled={busy}
              >
                ×
              </button>
            )}
          </li>
        ))}
      </ul>

      {team.can_manage && (
        <form className="roster-add" onSubmit={handleAdd}>
          {candidates.length === 0 ? (
            <p className="muted small">Все зарегистрированные игроки уже в составе.</p>
          ) : (
            <>
              <select
                className="input input--sm"
                value={selectedUserId}
                onChange={(e) => setUserId(e.target.value)}
                aria-label="Игрок для добавления"
              >
                {candidates.map((user) => (
                  <option key={user.id} value={user.id}>
                    {user.full_name || user.username} (@{user.username})
                  </option>
                ))}
              </select>
              <input
                className="input input--sm"
                placeholder="Игровой ник"
                value={inGameName}
                onChange={(e) => setInGameName(e.target.value)}
                maxLength={60}
              />
              <button type="submit" className="btn btn--primary btn--sm" disabled={busy}>
                Добавить игрока
              </button>
            </>
          )}
        </form>
      )}
    </article>
  )
}

export default function TeamsPage() {
  const { user } = useAuth()
  const [teams, setTeams] = useState([])
  const [users, setUsers] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busyId, setBusyId] = useState(null)
  const [creating, setCreating] = useState(false)
  const [showCreate, setShowCreate] = useState(false)
  const [form, setForm] = useState(EMPTY_FORM)
  const [search, setSearch] = useState('')

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    Promise.all([api.get('/teams/', { params: { page_size: 200 } }), api.get('/users/')])
      .then(([teamsRes, usersRes]) => {
        if (cancelled) return
        setTeams(teamsRes.data.results || [])
        setUsers(usersRes.data || [])
      })
      .catch((err) => {
        if (!cancelled) setError(extractError(err, 'Не удалось загрузить команды.'))
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  function update(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }))
  }

  const filteredTeams = useMemo(() => {
    const query = search.trim().toLowerCase()
    if (!query) return teams
    return teams.filter((team) => {
      const haystack = `${team.name} ${team.tag} ${team.captain.full_name || team.captain.username}`.toLowerCase()
      return haystack.includes(query)
    })
  }, [teams, search])

  async function handleCreate(event) {
    event.preventDefault()
    setError('')
    setNotice('')
    setCreating(true)
    try {
      const { data } = await api.post('/teams/', {
        name: form.name.trim(),
        tag: form.tag.trim().toUpperCase(),
        description: form.description.trim(),
      })
      setTeams((prev) => [...prev, data].sort((a, b) => a.name.localeCompare(b.name, 'ru')))
      setForm(EMPTY_FORM)
      setShowCreate(false)
      setNotice(`Команда «${data.name}» создана. Вы — её капитан, теперь можно добавлять игроков.`)
    } catch (err) {
      setError(extractError(err, 'Не удалось создать команду.'))
    } finally {
      setCreating(false)
    }
  }

  async function handleAddMember(team, payload) {
    setBusyId(team.id)
    setError('')
    setNotice('')
    try {
      const { data } = await api.post(`/teams/${team.id}/members/`, payload)
      setTeams((prev) => prev.map((item) => (item.id === team.id ? data : item)))
      setNotice(`Игрок добавлен в команду «${team.name}».`)
      return true
    } catch (err) {
      setError(extractError(err, 'Не удалось добавить игрока.'))
      return false
    } finally {
      setBusyId(null)
    }
  }

  async function handleRemoveMember(team, member) {
    if (!window.confirm(`Исключить игрока «${member.in_game_name}» из команды «${team.name}»?`)) return false
    setBusyId(team.id)
    setError('')
    setNotice('')
    try {
      const { data } = await api.delete(`/teams/${team.id}/members/${member.user.id}/`)
      setTeams((prev) => prev.map((item) => (item.id === team.id ? data : item)))
      setNotice(`Игрок «${member.in_game_name}» исключён из команды.`)
      return true
    } catch (err) {
      setError(extractError(err, 'Не удалось исключить игрока.'))
      return false
    } finally {
      setBusyId(null)
    }
  }

  async function handleRename(team, payload) {
    setBusyId(team.id)
    setError('')
    setNotice('')
    try {
      const { data } = await api.patch(`/teams/${team.id}/`, payload)
      setTeams((prev) =>
        prev.map((item) => (item.id === team.id ? data : item)).sort((a, b) => a.name.localeCompare(b.name, 'ru')),
      )
      setNotice(`Команда переименована: [${data.tag}] ${data.name}.`)
      return true
    } catch (err) {
      setError(extractError(err, 'Не удалось изменить команду.'))
      return false
    } finally {
      setBusyId(null)
    }
  }

  async function handleDelete(team) {
    if (
      !window.confirm(
        `Удалить команду «${team.name}»? Это возможно только если у неё нет активных заявок на турниры.`,
      )
    ) {
      return
    }
    setBusyId(team.id)
    setError('')
    setNotice('')
    try {
      await api.delete(`/teams/${team.id}/`)
      setTeams((prev) => prev.filter((item) => item.id !== team.id))
      setNotice(`Команда «${team.name}» удалена.`)
    } catch (err) {
      setError(extractError(err, 'Не удалось удалить команду.'))
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="stack">
      <div className="teams-toolbar">
        <h1>Команды</h1>
        <input
          type="search"
          className="input"
          aria-label="Поиск по командам"
          placeholder="Название, тег или капитан"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
        <button
          type="button"
          className="btn btn--primary"
          onClick={() => setShowCreate((prev) => !prev)}
        >
          {showCreate ? 'Скрыть форму' : 'Создать команду'}
        </button>
      </div>

      {error && <div className="alert alert--error">{error}</div>}
      {notice && <div className="alert alert--success">{notice}</div>}

      {showCreate && (
        <form className="create-panel" onSubmit={handleCreate}>
          <div className="create-panel__head">
            <h2>Новая команда</h2>
            <button
              type="button"
              className="btn btn--ghost btn--sm"
              onClick={() => setShowCreate(false)}
            >
              Закрыть
            </button>
          </div>
          <p className="muted small">
            Вы станете капитаном новой команды{user ? ` (${user.full_name || user.username})` : ''} и сможете
            управлять её составом.
          </p>

          <div className="form-grid">
            <label className="field">
              <span>Название *</span>
              <input
                className="input"
                placeholder="Например: Team Spirit"
                value={form.name}
                onChange={(e) => update('name', e.target.value)}
                maxLength={80}
                required
              />
            </label>

            <label className="field">
              <span>Тег *</span>
              <input
                className="input"
                placeholder="Например: SPIRIT (латиница, 2–12 символов)"
                value={form.tag}
                onChange={(e) => update('tag', e.target.value.toUpperCase())}
                maxLength={12}
                pattern="[A-Za-z0-9_\-]{2,12}"
                title="Латинские буквы, цифры, дефис или подчёркивание — от 2 до 12 символов"
                required
              />
            </label>
          </div>

          <label className="field">
            <span>Описание</span>
            <textarea
              className="input textarea"
              rows={3}
              placeholder="Дисциплина, уровень команды, достижения…"
              value={form.description}
              onChange={(e) => update('description', e.target.value)}
            />
          </label>

          <div className="form-actions">
            <button type="submit" className="btn btn--primary" disabled={creating}>
              {creating ? 'Создаём…' : 'Создать команду'}
            </button>
          </div>
        </form>
      )}

      {loading && (
        <div className="teams-grid">
          <div className="skeleton-block" />
          <div className="skeleton-block" />
          <div className="skeleton-block" />
        </div>
      )}

      {!loading && filteredTeams.length === 0 && (
        <div className="panel">
          <div className="empty-state">
            <h3>{teams.length === 0 ? 'Команд пока нет' : 'Ничего не найдено'}</h3>
            <p>
              {teams.length === 0
                ? 'Создайте первую команду — она появится в этом списке.'
                : 'Попробуйте изменить поисковый запрос.'}
            </p>
            {teams.length === 0 && (
              <button
                type="button"
                className="btn btn--primary btn--sm"
                onClick={() => setShowCreate(true)}
              >
                Создать команду
              </button>
            )}
          </div>
        </div>
      )}

      {!loading && filteredTeams.length > 0 && (
        <div className="teams-grid">
          {filteredTeams.map((team) => (
            <TeamCard
              key={team.id}
              team={team}
              users={users}
              busy={busyId === team.id}
              onAddMember={handleAddMember}
              onRemoveMember={handleRemoveMember}
              onDelete={handleDelete}
              onRename={handleRename}
            />
          ))}
        </div>
      )}
    </div>
  )
}
