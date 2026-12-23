import { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { extractError } from '../api/client'
import { useAuth } from '../context/AuthContext'

const EMPTY_FORM = {
  username: '',
  email: '',
  first_name: '',
  last_name: '',
  password: '',
  confirm: '',
}

export default function RegisterPage() {
  const { user, register, login } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState(EMPTY_FORM)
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

    if (form.password !== form.confirm) {
      setError('Пароли не совпадают.')
      return
    }
    if (form.password.length < 8) {
      setError('Пароль должен содержать минимум 8 символов.')
      return
    }

    setSubmitting(true)
    try {
      await register({
        username: form.username.trim(),
        email: form.email.trim(),
        first_name: form.first_name.trim(),
        last_name: form.last_name.trim(),
        password: form.password,
      })
      await login(form.username.trim(), form.password)
      navigate('/tournaments', { replace: true })
    } catch (err) {
      setError(extractError(err, 'Не удалось создать учётную запись.'))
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

      <div className="auth-wrap auth-wrap--single">
        <section className="auth-panel">
          <h1>Регистрация</h1>
          <p className="auth-panel__lead">
            Создайте учётную запись игрока или капитана: участвуйте в личных турнирах, собирайте команду
            и подавайте заявки.
          </p>

          {error && <div className="alert alert--error">{error}</div>}

          <form onSubmit={handleSubmit} className="form">
            <div className="form-grid">
              <label className="field">
                <span>Имя пользователя *</span>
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
                <span>Email</span>
                <input
                  className="input"
                  type="email"
                  value={form.email}
                  onChange={(e) => update('email', e.target.value)}
                  autoComplete="email"
                />
              </label>

              <label className="field">
                <span>Имя</span>
                <input
                  className="input"
                  value={form.first_name}
                  onChange={(e) => update('first_name', e.target.value)}
                  autoComplete="given-name"
                />
              </label>

              <label className="field">
                <span>Фамилия</span>
                <input
                  className="input"
                  value={form.last_name}
                  onChange={(e) => update('last_name', e.target.value)}
                  autoComplete="family-name"
                />
              </label>

              <label className="field">
                <span>Пароль *</span>
                <input
                  className="input"
                  type="password"
                  value={form.password}
                  onChange={(e) => update('password', e.target.value)}
                  autoComplete="new-password"
                  minLength={8}
                  required
                />
              </label>

              <label className="field">
                <span>Повторите пароль *</span>
                <input
                  className="input"
                  type="password"
                  value={form.confirm}
                  onChange={(e) => update('confirm', e.target.value)}
                  autoComplete="new-password"
                  minLength={8}
                  required
                />
              </label>
            </div>

            <button type="submit" className="btn btn--primary btn--block" disabled={submitting}>
              {submitting ? 'Создаём…' : 'Создать учётную запись'}
            </button>
          </form>

          <p className="auth-links">
            Уже есть аккаунт? <Link to="/login">Войти</Link>
          </p>
        </section>
      </div>
    </>
  )
}
