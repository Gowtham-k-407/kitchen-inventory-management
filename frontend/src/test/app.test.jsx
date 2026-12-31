import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { ToastProvider } from '../components/ui/ToastProvider'
import { AuthProvider } from '../context/AuthContext'

function renderAt(path) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <ToastProvider>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </ToastProvider>
    </MemoryRouter>,
  )
}

describe('KIM Redesigned Frontend — Role, Business-Size & UI Verification', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.restoreAllMocks()
  })

  it('renders redesigned landing page and business registration options including pushcart', async () => {
    const user = userEvent.setup()
    renderAt('/')

    expect(screen.getByText(/Smart kitchen inventory from a single pushcart/i)).toBeInTheDocument()
    await user.click(screen.getByText(/Register Business/i))
    expect(await screen.findByText(/Register your food business/i)).toBeInTheDocument()
    expect(screen.getByRole('option', { name: 'Pushcart' })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: 'Multi-Branch Restaurant Chain' })).toBeInTheDocument()
  })

  it('renders simplified stall overview without branch management for a single pushcart tenant', async () => {
    localStorage.setItem(
      'kim_session_v1',
      JSON.stringify({
        accessToken: 'fake-token',
        refreshToken: 'fake-refresh',
        user: { id: 'u1', email: 'cart@kim-demo.com', full_name: 'Cart Owner', is_platform_admin: false },
        tenants: [
          {
            id: 't1',
            business_name: 'Street Spice Cart',
            business_type: 'PUSHCART',
            locations: [{ id: 'l1', location_name: 'Mobile Cart', location_type: 'MOBILE_CART' }],
          },
        ],
        activeTenantId: 't1',
        activeLocationId: 'l1',
        permissionsByTenant: {
          t1: ['inventory.read', 'inventory.create', 'inventory.consume', 'billing.import', 'expiry.read', 'forecast.read'],
        },
      }),
    )

    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      status: 200,
      text: async () => '[]',
    })

    renderAt('/app')

    expect(await screen.findByText(/Street Spice Cart — Stall Overview/i)).toBeInTheDocument()
    expect(screen.getAllByText(/Quick Stock & Usage/i).length).toBeGreaterThan(0)
    expect(screen.queryByText(/^Locations$/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/^Team & Roles$/i)).not.toBeInTheDocument()
  })

  it('renders kitchen prep dashboard for Cook role and hides management links', async () => {
    localStorage.setItem(
      'kim_session_v1',
      JSON.stringify({
        accessToken: 'fake-token',
        refreshToken: 'fake-refresh',
        user: { id: 'u2', email: 'cook@kim-demo.com', full_name: 'Line Cook', is_platform_admin: false },
        tenants: [
          {
            id: 't2',
            business_name: 'Spice Chain',
            business_type: 'CHAIN',
            locations: [
              { id: 'l1', location_name: 'Branch 1', location_type: 'RESTAURANT' },
              { id: 'l2', location_name: 'Branch 2', location_type: 'RESTAURANT' },
            ],
          },
        ],
        activeTenantId: 't2',
        activeLocationId: 'l1',
        permissionsByTenant: {
          t2: ['inventory.read', 'inventory.consume', 'inventory.restock_request', 'recipe.read', 'expiry.read'],
        },
      }),
    )

    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      status: 200,
      text: async () => '[]',
    })

    renderAt('/app')

    expect(await screen.findByText(/Kitchen Prep Overview/i)).toBeInTheDocument()
    expect(screen.getByText(/Dishes & Recipes/i)).toBeInTheDocument()
    expect(screen.queryByText(/Team & Roles/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/Vendors/i)).not.toBeInTheDocument()
  })

  it('renders Business Owner dashboard with valuation & branch context and Settings route', async () => {
    localStorage.setItem(
      'kim_session_v1',
      JSON.stringify({
        accessToken: 'fake-token',
        refreshToken: 'fake-refresh',
        user: { id: 'u3', email: 'owner@kim-demo.com', full_name: 'Chain Owner', is_platform_admin: false },
        tenants: [
          {
            id: 't3',
            business_name: 'Royal Spice Chain',
            business_type: 'CHAIN',
            status: 'ACTIVE',
            locations: [
              { id: 'l1', location_name: 'Branch 1', location_type: 'RESTAURANT' },
              { id: 'l2', location_name: 'Branch 2', location_type: 'CLOUD_KITCHEN' },
            ],
          },
        ],
        activeTenantId: 't3',
        activeLocationId: 'l1',
        permissionsByTenant: {
          t3: [
            'tenant.update',
            'location.manage',
            'roles.manage',
            'inventory.read',
            'inventory.create',
            'billing.import',
            'expiry.read',
            'promotion.read',
            'procurement.read',
            'forecast.read',
          ],
        },
      }),
    )

    vi.spyOn(globalThis, 'fetch').mockResolvedValue({
      ok: true,
      status: 200,
      text: async () => '[]',
    })

    renderAt('/app')
    expect(await screen.findByText(/Business Operations Overview/i)).toBeInTheDocument()
    expect(screen.getByText(/Usable Stock Valuation/i)).toBeInTheDocument()
    expect(screen.getByText(/Settings/i)).toBeInTheDocument()
  })
})
