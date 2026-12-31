import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AppRoutes } from '../App'
import { AuthProvider } from '../context/AuthContext'

describe('KIM Frontend Role & Business-Size Adaptive UI', () => {
  beforeEach(() => {
    localStorage.clear()
    vi.restoreAllMocks()
  })

  it('renders landing page and registration business model options including pushcart', async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter initialEntries={['/']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    )

    expect(screen.getByText(/Smart kitchen inventory from a single pushcart/i)).toBeInTheDocument()
    await user.click(screen.getByText(/Register Business/i))
    expect(await screen.findByText(/Register your food business/i)).toBeInTheDocument()
    expect(screen.getByRole('option', { name: 'Pushcart' })).toBeInTheDocument()
    expect(screen.getByRole('option', { name: 'Multi-Branch Restaurant Chain' })).toBeInTheDocument()
  })

  it('shows simplified UI without branch management for a single pushcart tenant', async () => {
    localStorage.setItem(
      'kim_session_v1',
      JSON.stringify({
        accessToken: 'fake-token',
        refreshToken: 'fake-refresh',
        user: { id: 'u1', email: 'cart@kim.test', full_name: 'Cart Owner', is_platform_admin: false },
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

    render(
      <MemoryRouter initialEntries={['/app']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    )

    expect(await screen.findByText(/My Stall Overview/i)).toBeInTheDocument()
    expect(screen.getByText(/Quick Stock & Usage/i)).toBeInTheDocument()
    expect(screen.queryByText(/^Locations$/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/^Team & Roles$/i)).not.toBeInTheDocument()
  })

  it('hides management links for Cook role while keeping recipe and consumption navigation', async () => {
    localStorage.setItem(
      'kim_session_v1',
      JSON.stringify({
        accessToken: 'fake-token',
        refreshToken: 'fake-refresh',
        user: { id: 'u2', email: 'cook@kim.test', full_name: 'Line Cook', is_platform_admin: false },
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

    render(
      <MemoryRouter initialEntries={['/app']}>
        <AuthProvider>
          <AppRoutes />
        </AuthProvider>
      </MemoryRouter>,
    )

    expect(await screen.findByText(/Dishes & Recipes/i)).toBeInTheDocument()
    expect(screen.queryByText(/Team & Roles/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/Vendors/i)).not.toBeInTheDocument()
  })
})
