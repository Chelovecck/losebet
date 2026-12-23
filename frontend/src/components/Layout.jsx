import { NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

export default function Layout({ children }) {
  const { user, logout, isStaff } = useAuth()
  const navigate = useNavigate()
  const displayName = (user?.full_name || user?.username || '').split(' ')[0]

  async function handleLogout() {
    await logout()
    navigate('/login', { replace: true })
  }

  return (
    <div className="app-shell">
      <header className="site-header">
        <div className="site-header__inner">
          <NavLink to="/tournaments" className="brand">
            LOSE<span className="brand__accent">BET</span>
          </NavLink>

          <nav className="main-nav">
            <NavLink to="/tournaments" className="main-nav__link">
              Турниры
            </NavLink>
            <NavLink to="/teams" className="main-nav__link">
              Команды
            </NavLink>
            {isStaff && (
              <NavLink to="/dashboard" className="main-nav__link">
                Дашборд
              </NavLink>
            )}
          </nav>

          <div className="user-box">
            <span className="user-box__name">
              {displayName} · {isStaff ? 'организатор' : 'игрок'}
            </span>
            <button type="button" className="link-button" onClick={handleLogout}>
              Выйти
            </button>
          </div>
        </div>
      </header>

      <main className="page">{children}</main>

      <footer className="site-footer">
        <span>Losebet — организация киберспортивных турниров</span>
        <span>React · Django REST · PostgreSQL</span>
      </footer>
    </div>
  )
}
