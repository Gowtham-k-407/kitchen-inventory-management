import { Badge, Button, Col, Container, Form, Nav, Navbar, Row } from 'react-bootstrap'
import { NavLink, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

export function Layout({ children }) {
  const {
    user,
    tenants,
    activeTenant,
    activeLocation,
    setActiveLocationId,
    selectTenant,
    hasPermission,
    isSmallBusiness,
    logout,
  } = useAuth()
  const navigate = useNavigate()

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  const navItems = [
    { to: '/app', label: isSmallBusiness ? 'My Stall Overview' : 'Dashboard', show: true, end: true },
    { to: '/app/inventory', label: isSmallBusiness ? 'Quick Stock & Usage' : 'Inventory & Transfers', show: hasPermission('inventory.read') },
    { to: '/app/recipes', label: 'Dishes & Recipes', show: hasPermission('recipe.read') },
    { to: '/app/sales', label: isSmallBusiness ? 'Sales Entry' : 'Billing & Sales', show: hasPermission('billing.read') || hasPermission('billing.import') },
    { to: '/app/forecasts', label: isSmallBusiness ? 'Demand Insights' : 'Demand Forecasting', show: hasPermission('forecast.read') || hasPermission('forecast.run') },
    { to: '/app/expiry', label: isSmallBusiness ? 'Expiry Alerts' : 'Expiry & Promotions', show: hasPermission('expiry.read') || hasPermission('promotion.read') },
    { to: '/app/vendors', label: 'Vendors', show: !isSmallBusiness && hasPermission('vendor.read') },
    { to: '/app/procurement', label: 'Procurement & POs', show: hasPermission('procurement.read') || hasPermission('inventory.restock_request') },
    { to: '/app/team', label: 'Team & Roles', show: !isSmallBusiness && (hasPermission('users.read') || hasPermission('roles.read')) },
    { to: '/app/locations', label: 'Locations', show: !isSmallBusiness && hasPermission('location.manage') },
    { to: '/app/platform', label: 'Platform Admin', show: Boolean(user?.is_platform_admin) },
  ].filter((item) => item.show)

  return (
    <div>
      <Navbar bg="white" className="border-bottom px-3 shadow-sm" expand="lg">
        <Navbar.Brand className="fw-bold text-primary">
          KIM <Badge bg="primary-subtle" text="primary" className="ms-1 fw-normal">SaaS</Badge>
        </Navbar.Brand>
        <div className="ms-auto d-flex align-items-center gap-2 flex-wrap">
          {tenants.length > 1 && (
            <Form.Select
              size="sm"
              style={{ width: 'auto' }}
              value={activeTenant?.id || ''}
              onChange={(e) => selectTenant(e.target.value)}
              aria-label="Select business tenant"
            >
              {tenants.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.business_name}
                </option>
              ))}
            </Form.Select>
          )}
          {activeTenant && !isSmallBusiness && activeTenant.locations?.length > 0 && (
            <Form.Select
              size="sm"
              style={{ width: 'auto' }}
              value={activeLocation?.id || ''}
              onChange={(e) => setActiveLocationId(e.target.value)}
              aria-label="Select operating location"
            >
              {activeTenant.locations.map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.location_name} ({loc.location_type})
                </option>
              ))}
            </Form.Select>
          )}
          {isSmallBusiness && activeLocation && (
            <Badge bg="success-subtle" text="success">
              {activeLocation.location_name}
            </Badge>
          )}
          <span className="text-muted small d-none d-md-inline">{user?.full_name}</span>
          <Button variant="outline-secondary" size="sm" onClick={handleLogout}>
            Sign Out
          </Button>
        </div>
      </Navbar>

      <Container fluid>
        <Row>
          <Col md={3} lg={2} className="kim-sidebar py-3 px-2">
            {activeTenant && (
              <div className="px-2 pb-3 mb-2 border-bottom">
                <div className="fw-semibold small">{activeTenant.business_name}</div>
                <div className="text-muted" style={{ fontSize: '0.75rem' }}>
                  {activeTenant.business_type.replace('_', ' ')}
                </div>
              </div>
            )}
            <Nav className="flex-column gap-1">
              {navItems.map((item) => (
                <Nav.Link
                  key={item.to}
                  as={NavLink}
                  to={item.to}
                  end={item.end}
                  className="kim-nav-link"
                >
                  {item.label}
                </Nav.Link>
              ))}
            </Nav>
          </Col>
          <Col md={9} lg={10} className="p-4">
            {children}
          </Col>
        </Row>
      </Container>
    </div>
  )
}
