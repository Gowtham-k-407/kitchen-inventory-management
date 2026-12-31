const API_BASE = import.meta.env.VITE_API_BASE_URL || ''

export class ApiError extends Error {
  constructor(message, status, code, details = null) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }
}

let authHooks = {
  getAccessToken: () => null,
  getTenantId: () => null,
  getLocationId: () => null,
  refreshSession: async () => null,
  onAuthFailure: () => {},
}

export function configureApiClient(hooks) {
  authHooks = { ...authHooks, ...hooks }
}

export async function apiRequest(path, options = {}) {
  const {
    method = 'GET',
    body,
    headers = {},
    rawBody = false,
    skipAuth = false,
    omitLocation = false,
    _retried = false,
  } = options

  const reqHeaders = { ...headers }
  if (!rawBody && body !== undefined && !reqHeaders['Content-Type']) {
    reqHeaders['Content-Type'] = 'application/json'
  }

  if (!skipAuth) {
    const token = authHooks.getAccessToken()
    if (token) {
      reqHeaders['Authorization'] = `Bearer ${token}`
    }
    const tenantId = authHooks.getTenantId()
    if (tenantId && !reqHeaders['X-Tenant-ID']) {
      reqHeaders['X-Tenant-ID'] = tenantId
    }
    const locationId = authHooks.getLocationId()
    if (!omitLocation && locationId && !reqHeaders['X-Location-ID']) {
      reqHeaders['X-Location-ID'] = locationId
    }
  }

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers: reqHeaders,
    body: body === undefined ? undefined : rawBody ? body : JSON.stringify(body),
  })

  if (response.status === 401 && !skipAuth && !_retried) {
    const newToken = await authHooks.refreshSession()
    if (newToken) {
      return apiRequest(path, { ...options, _retried: true })
    }
    authHooks.onAuthFailure()
  }

  if (response.status === 204) {
    return null
  }

  const text = await response.text()
  let parsed = null
  try {
    parsed = text ? JSON.parse(text) : null
  } catch {
    parsed = { message: text }
  }

  if (!response.ok) {
    throw new ApiError(
      parsed?.message || `Request failed (${response.status})`,
      response.status,
      parsed?.code || `HTTP_${response.status}`,
      parsed?.details || null,
    )
  }
  return parsed
}
