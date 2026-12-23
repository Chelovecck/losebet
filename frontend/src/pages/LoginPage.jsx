import { useState } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { extractError } from '../api/client'
import { useAuth } from '../context/AuthContext'

const DEMO_ACCOUNTS = [
  { username: 'admin', password: 'admin12345', label: 'admin' },
  { username: 'organizer', password: 'organizer12345', label: 'organizer' },
  { username: 'chopper', password: 'captain12345', label: 'chopper · капитан' },
  { username: 'donk', password: 'player12345', label: 'donk · игрок' },
]

const DEMO_RESULTS = [
  { meta: 'CS2 · Кубок осени · полуфинал', left: 'FURIA', score: '2 : 1', right: 'MOUZ' },
  { meta: 'Dota 2 · Лига выходного дня · тур 2', left: 'Team Spirit', score: '2 : 0', right: 'MOUZ' },
  { meta: 'Dota 2 · Лига выходного дня · тур 1', left: 'FURIA', score: '2 : 1', right: 'MOUZ' },
]

export default function LoginPage() {
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const [form, setForm] = useState({ username: '', password: '' })
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  if (user) {
    return <Navigate to="/tournaments" replace />
  }

  function update(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }))
  }

  async function handleSubmit(event) {
    event.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await login(form.username.trim(), form.password)
      navigate(location.state?.from || '/tournaments', { replace: true })
    } catch (err) {
      setError(extractError(err, 'Не удалось войти. Проверьте логин и пароль.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <>
      <header className="site-header">
        <div className="site-header__inner site-header__inner--narrow">
          <Link to="/login" className="brand">
            LOSE<span className="brand__accent">BET</span>
          </Link>
        </div>
      </header>

      <div className="auth-wrap">
        <form className="auth-panel" onSubmit={handleSubmit}>
          <h1>Вход</h1>

          {error && <div className="alert alert--error">{error}</div>}

          <div className="form">
            <label className="field">
              <span>Имя пользователя</span>
              <input
                className="input"
                value={form.username}
                onChange={(e) => update('username', e.target.value)}
                autoComplete="username"
                required
                autoFocus
              />
            </label>

            <label className="field">
              <span>Пароль</span>
              <input
                className="input"
                type="password"
                value={form.password}
                onChange={(e) => update('password', e.target.value)}
                autoComplete="current-password"
                required
              />
            </label>

            <button type="submit" className="btn btn--primary btn--block" disabled={submitting}>
              {submitting ? 'Входим…' : 'Войти'}
            </button>
          </div>

          <p className="auth-links">
            <Link to="/register">Зарегистрироваться</Link>
          </p>

          <div className="auth-divider">Демо-доступы</div>
          <div className="demo-row">
            {DEMO_ACCOUNTS.map((account) => (
              <button
                key={account.username}
                type="button"
                className="demo-chip"
                onClick={() => setForm({ username: account.username, password: account.password })}
              >
                {account.label}
              </button>
            ))}
          </div>
        </form>

        <section className="auth-panel auth-panel--flush" aria-label="Последние результаты">
          <h2 className="panel__head">Последние результаты</h2>
          {DEMO_RESULTS.map((item) => (
            <div key={item.meta} className="result-strip">
              <div className="result-strip__meta">{item.meta}</div>
              <div className="result-strip__score">
                <b>{item.left}</b>
                <b className="num">{item.score}</b>
                <span className="right">{item.right}</span>
              </div>
            </div>
          ))}
        </section>
      </div>
    </>
  )
}
