import { Navigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

export default function StaffRoute({ children }) {
  const { isStaff } = useAuth()
  if (!isStaff) {
    return <Navigate to="/tournaments" replace />
  }
  return children
}
