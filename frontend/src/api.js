
const BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'

const TOKEN_KEY = 'payshield_access_token'

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: token => localStorage.setItem(TOKEN_KEY, token),
  clear: () => localStorage.removeItem(TOKEN_KEY),
}

async function request(path, options = {}) {
  const headers = new Headers(options.headers || {})
  const token = tokenStore.get()

  if (token) {
    headers.set('Authorization', `Bearer ${token}`)
  }

  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers.has('Content-Type')
  ) {
    headers.set('Content-Type', 'application/json')
  }

  const response = await fetch(`${BASE}${path}`, {
    ...options,
    headers,
  })

  const type = response.headers.get('content-type') || ''

  const data = type.includes('application/json')
    ? await response.json()
    : await response.text()

  if (!response.ok) {
    if (response.status === 401) {
      tokenStore.clear()
    }

    throw new Error(data?.detail || `Request failed (${response.status})`)
  }

  return data
}

export const api = {
  // Authentication
  register: body =>
    request('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  login: async (email, password) => {
    const form = new URLSearchParams({
      username: email,
      password,
    })

    const result = await request('/api/v1/auth/login', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: form,
    })

    tokenStore.set(result.access_token)
    return result
  },

  me: () => request('/api/v1/auth/me'),

  logout: () => tokenStore.clear(),

  // Health
  health: () => request('/health'),

  // Payments
  payments: () => request('/api/v1/payments'),

  payment: id =>
    request(`/api/v1/payments/${encodeURIComponent(id)}`),

  // Payment events
  events: id =>
    request(`/api/v1/payments/${encodeURIComponent(id)}/events`),

  // Incidents
  incidents: status =>
    request(`/api/v1/incidents${status ? `?status=${status}` : ''}`),

  incident: id =>
    request(`/api/v1/incidents/${encodeURIComponent(id)}`),

  acknowledgeIncident: (id, body) =>
    request(`/api/v1/incidents/${encodeURIComponent(id)}/acknowledge`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  investigateIncident: (id, body) =>
    request(`/api/v1/incidents/${encodeURIComponent(id)}/investigate`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  resolveIncident: (id, body) =>
    request(`/api/v1/incidents/${encodeURIComponent(id)}/resolve`, {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  // Reconciliation
  reconcile: file => {
    const form = new FormData()
    form.append('file', file)

    return request('/api/v1/reconciliation/import', {
      method: 'POST',
      body: form,
    })
  },

  reconciliationRun: id =>
    request(`/api/v1/reconciliation/runs/${encodeURIComponent(id)}`),

  // Analytics
  analytics: () => request('/api/v1/analytics'),

  // Providers
  providers: () => request('/api/v1/providers'),

  // Audit logs
  auditLogs: () => request('/api/v1/audit-logs'),

  // Financial ledger
  ledgerAccounts: () =>
    request('/api/v1/ledger/accounts'),

  ledgerEntries: () =>
    request('/api/v1/ledger/entries'),

  createLedgerAccount: body =>
    request('/api/v1/ledger/accounts', {
      method: 'POST',
      body: JSON.stringify(body),
    }),

  postJournalEntry: body =>
    request('/api/v1/ledger/entries', {
      method: 'POST',
      body: JSON.stringify(body),
    }),
}