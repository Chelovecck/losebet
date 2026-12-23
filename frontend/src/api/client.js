import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  withCredentials: true,
  xsrfCookieName: 'losebet_csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
})

function getCookie(name) {
  const match = document.cookie.match(new RegExp('(^|;\\s*)' + name + '=([^;]*)'))
  return match ? decodeURIComponent(match[2]) : null
}

let csrfRequest = null

/**
 * Гарантирует наличие CSRF-cookie. Django выдаёт токен на /api/auth/csrf/.
 */
export function ensureCsrf() {
  if (!csrfRequest) {
    csrfRequest = api.get('/auth/csrf/').catch(() => null)
  }
  return csrfRequest
}

export function resetCsrf() {
  csrfRequest = null
}

api.interceptors.request.use(async (config) => {
  const method = (config.method || 'get').toLowerCase()
  const isSafe = ['get', 'head', 'options'].includes(method)
  if (!isSafe) {
    await ensureCsrf()
    const token = getCookie('losebet_csrftoken')
    if (token) {
      config.headers = config.headers || {}
      config.headers['X-CSRFToken'] = token
    }
  }
  return config
})

/**
 * Достаёт человекочитаемое сообщение из ответа DRF.
 */
export function extractError(error, fallback = 'Что-то пошло не так. Попробуйте ещё раз.') {
  const data = error?.response?.data
  if (!data) return error?.message || fallback
  if (typeof data === 'string') return data
  if (typeof data.detail === 'string') return data.detail

  const parts = []
  for (const [field, value] of Object.entries(data)) {
    const text = Array.isArray(value) ? value.join(' ') : String(value)
    parts.push(field === 'non_field_errors' ? text : `${field}: ${text}`)
  }
  return parts.length ? parts.join('\n') : fallback
}

export default api
