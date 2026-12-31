import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { apiRequest, configureApiClient } from '../api/client'

const STORAGE_KEY = 'kim_session_v1'
const AuthContext = createContext(null)

function loadStoredSession() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    return raw ? JSON.parse(raw) : null
  } catch {
    return null
  }
}

export function AuthProvider({ children }) {
  const initial = loadStoredSession()
  const [accessToken, setAccessToken] = useState(initial?.accessToken || null)
  const [refreshToken, setRefreshToken] = useState(initial?.refreshToken || null)
  const [user, setUser] = useState(initial?.user || null)
  const [tenants, setTenants] = useState(initial?.tenants || [])
  const [activeTenantId, setActiveTenantId] = useState(initial?.activeTenantId || null)
  const [activeLocationId, setActiveLocationId] = useState(initial?.activeLocationId || null)
  const [permissionsByTenant, setPermissionsByTenant] = useState(initial?.permissionsByTenant || {})
  const [loadingProfile, setLoadingProfile] = useState(false)

  const persist = useCallback((next) => {
    try {
      if (!next?.accessToken) {
        localStorage.removeItem(STORAGE_KEY)
      } else {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next))
      }
    } catch {
      // Ignore storage errors
    }
  }, [])

  const clearSession = useCallback(() => {
    setAccessToken(null)
    setRefreshToken(null)
    setUser(null)
    setTenants([])
    setActiveTenantId(null)
    setActiveLocationId(null)
    setPermissionsByTenant({})
    persist(null)
  }, [persist])

  const applyTokenPayload = useCallback(
    (data, preferredTenantId = null) => {
      const tenantList = data.tenants || []
      const nextTenantId = preferredTenantId || activeTenantId || tenantList[0]?.id || null
      const matchedTenant = tenantList.find((t) => t.id === nextTenantId) || tenantList[0]
      const nextLocId =
        matchedTenant?.locations?.find((l) => l.id === activeLocationId)?.id ||
        matchedTenant?.locations?.[0]?.id ||
        null

      setAccessToken(data.access_token)
      setRefreshToken(data.refresh_token)
      setUser(data.user)
      setTenants(tenantList)
      setActiveTenantId(nextTenantId)
      setActiveLocationId(nextLocId)

      persist({
        accessToken: data.access_token,
        refreshToken: data.refresh_token,
        user: data.user,
        tenants: tenantList,
        activeTenantId: nextTenantId,
        activeLocationId: nextLocId,
        permissionsByTenant,
      })
    },
    [activeTenantId, activeLocationId, permissionsByTenant, persist],
  )

  const refreshProfile = useCallback(async () => {
    if (!accessToken) return
    setLoadingProfile(true)
    try {
      const me = await apiRequest('/api/v1/auth/me')
      setUser(me.user)
      setTenants(me.tenants || [])
      setPermissionsByTenant(me.permissions_by_tenant || {})
      const tId = activeTenantId || me.tenants?.[0]?.id || null
      const tObj = (me.tenants || []).find((t) => t.id === tId) || me.tenants?.[0]
      const lId =
        tObj?.locations?.find((l) => l.id === activeLocationId)?.id || tObj?.locations?.[0]?.id || null
      setActiveTenantId(tId)
      setActiveLocationId(lId)
      persist({
        accessToken,
        refreshToken,
        user: me.user,
        tenants: me.tenants || [],
        activeTenantId: tId,
        activeLocationId: lId,
        permissionsByTenant: me.permissions_by_tenant || {},
      })
    } finally {
      setLoadingProfile(false)
    }
  }, [accessToken, refreshToken, activeTenantId, activeLocationId, persist])

  const refreshSession = useCallback(async () => {
    if (!refreshToken) return null
    try {
      const data = await apiRequest('/api/v1/auth/refresh', {
        method: 'POST',
        body: { refresh_token: refreshToken, tenant_id: activeTenantId },
        skipAuth: true,
      })
      applyTokenPayload(data, activeTenantId)
      return data.access_token
    } catch {
      return null
    }
  }, [refreshToken, activeTenantId, applyTokenPayload])

  useEffect(() => {
    configureApiClient({
      getAccessToken: () => accessToken,
      getTenantId: () => activeTenantId,
      getLocationId: () => activeLocationId,
      refreshSession,
      onAuthFailure: clearSession,
    })
  }, [accessToken, activeTenantId, activeLocationId, refreshSession, clearSession])

  useEffect(() => {
    if (accessToken && Object.keys(permissionsByTenant).length === 0) {
      refreshProfile().catch(() => {})
    }
  }, [accessToken]) // eslint-disable-line react-hooks/exhaustive-deps

  const login = async (email, password) => {
    const data = await apiRequest('/api/v1/auth/login', {
      method: 'POST',
      body: { email, password },
      skipAuth: true,
    })
    applyTokenPayload(data)
    // Fetch /me immediately so permissions are populated
    setTimeout(() => {
      apiRequest('/api/v1/auth/me', {
        headers: { Authorization: `Bearer ${data.access_token}` },
      })
        .then((me) => {
          setTenants(me.tenants || [])
          setPermissionsByTenant(me.permissions_by_tenant || {})
        })
        .catch(() => {})
    }, 0)
    return data
  }

  const registerBusiness = async (payload) => {
    const data = await apiRequest('/api/v1/auth/register-business', {
      method: 'POST',
      body: payload,
      skipAuth: true,
    })
    applyTokenPayload(data)
    const me = await apiRequest('/api/v1/auth/me', {
      headers: { Authorization: `Bearer ${data.access_token}` },
    })
    setPermissionsByTenant(me.permissions_by_tenant || {})
    return data
  }

  const registerInvited = async (payload) => {
    const data = await apiRequest('/api/v1/auth/register-invited', {
      method: 'POST',
      body: payload,
      skipAuth: true,
    })
    applyTokenPayload(data)
    const me = await apiRequest('/api/v1/auth/me', {
      headers: { Authorization: `Bearer ${data.access_token}` },
    })
    setPermissionsByTenant(me.permissions_by_tenant || {})
    return data
  }

  const logout = async () => {
    if (refreshToken) {
      try {
        await apiRequest('/api/v1/auth/logout', {
          method: 'POST',
          body: { refresh_token: refreshToken },
          skipAuth: true,
        })
      } catch {
        // Proceed with local clear
      }
    }
    clearSession()
  }

  const activeTenant = useMemo(
    () => tenants.find((t) => t.id === activeTenantId) || tenants[0] || null,
    [tenants, activeTenantId],
  )

  const activeLocation = useMemo(
    () =>
      activeTenant?.locations?.find((l) => l.id === activeLocationId) ||
      activeTenant?.locations?.[0] ||
      null,
    [activeTenant, activeLocationId],
  )

  const activePermissions = useMemo(() => {
    if (!activeTenant) return new Set()
    return new Set(permissionsByTenant[activeTenant.id] || [])
  }, [activeTenant, permissionsByTenant])

  const hasPermission = useCallback(
    (perm) => {
      if (user?.is_platform_admin && perm.startsWith('platform.')) return true
      return activePermissions.has(perm)
    },
    [activePermissions, user],
  )

  const isSmallBusiness = useMemo(() => {
    if (!activeTenant) return false
    const smallTypes = new Set(['PUSHCART', 'FOOD_TRUCK', 'FOOD_STALL'])
    return smallTypes.has(activeTenant.business_type) && (activeTenant.locations?.length || 1) <= 1
  }, [activeTenant])

  const selectTenant = (tenantId) => {
    setActiveTenantId(tenantId)
    const tObj = tenants.find((t) => t.id === tenantId)
    setActiveLocationId(tObj?.locations?.[0]?.id || null)
  }

  return (
    <AuthContext.Provider
      value={{
        accessToken,
        user,
        tenants,
        activeTenant,
        activeLocation,
        activeTenantId,
        activeLocationId,
        setActiveLocationId,
        selectTenant,
        hasPermission,
        isSmallBusiness,
        loadingProfile,
        refreshProfile,
        login,
        registerBusiness,
        registerInvited,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
