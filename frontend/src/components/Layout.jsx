import { useState } from 'react'
import { Badge, Breadcrumb, Button, Col, Container, Dropdown, Form, Nav, Navbar, Offcanvas, Row } from 'react-bootstrap'
import { Link, NavLink, useLocation, useNavigate } from 'react-router-dom'
import {
  AlertTriangle,
  BarChart3,
  Building2,
  ChefHat,
  ClipboardList,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  Package,
  Receipt,
  Settings,
  ShieldCheck,
  Store,
  Truck,
  User,
  Users,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'
import { KimBrandMark } from './ui/KitchenGraphics'

const ROUTE_TITLES = {
  '/app': 'Overview',
  '/app/inventory': 'Inventory & Batches',
  '/app/recipes': 'Dishes & Recipes',
  '/app/sales': 'Billing & POS Sales',
  '/app/forecasts': 'Demand Forecasting',
  '/app/expiry': 'Expiry & Promotions',
  '/app/vendors': 'Vendors',
  '/app/procurement': 'Procurement & POs',
  '/app/team': 'Team & Roles',
  '/app/locations': 'Locations',
  '/app/settings': 'Settings',
  '/app/platform': 'Platform Admin',
}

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
  const location = useLocation()
  const [mobileNavOpen, setMobileNavOpen] = useState(false)

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  const sections = [
    {
      title: 'Operations',
      items: [
        {
          to: '/app',
          label: isSmallBusiness ? 'My Stall Overview' : 'Dashboard',
          icon: LayoutDashboard,
          show: true,
          end: true,
        },
        {
          to: '/app/inventory',
          label: isSmallBusiness ? 'Quick Stock & Usage' : 'Inventory & Transfers',
          icon: Package,
          show: hasPermission('inventory.read'),
        },
        {
          to: '/app/recipes',
          label: 'Dishes & Recipes',
          icon: ChefHat,
          show: hasPermission('recipe.read'),
        },
        {
          to: '/app/sales',
          label: isSmallBusiness ? 'Sales Entry' : 'Billing & POS',
          icon: Receipt,
          show: hasPermission('billing.read') || hasPermission('billing.import'),
        },
      ],
    },
    {
      title: 'Intelligence',
      items: [
        {
          to: '/app/forecasts',
          label: isSmallBusiness ? 'Demand Insights' : 'Demand Forecasting',
          icon: BarChart3,
          show: hasPermission('forecast.read') || hasPermission('forecast.run'),
        },
        {
          to: '/app/expiry',
          label: isSmallBusiness ? 'Expiry Alerts' : 'Expiry & Promotions',
          icon: AlertTriangle,
          show: hasPermission('expiry.read') || hasPermission('promotion.read'),
        },
      ],
    },
    {
      title: 'Supply Chain',
      items: [
        {
          to: '/app/vendors',
          label: 'Vendors',
          icon: Truck,
          show: !isSmallBusiness && hasPermission('vendor.read'),
        },
        {
          to: '/app/procurement',
          label: 'Procurement & POs',
          icon: ClipboardList,
          show: hasPermission('procurement.read') || hasPermission('inventory.restock_request'),
        },
      ],
    },
    {
      title: 'Administration',
      items: [
        {
          to: '/app/team',
          label: 'Team & Roles',
          icon: Users,
          show: !isSmallBusiness && (hasPermission('users.read') || hasPermission('roles.read')),
        },
        {
          to: '/app/locations',
          label: 'Locations',
          icon: MapPin,
          show: !isSmallBusiness && hasPermission('location.manage'),
        },
        {
          to: '/app/settings',
          label: 'Settings',
          icon: Settings,
          show: Boolean(activeTenant),
        },
        {
          to: '/app/platform',
          label: 'Platform Admin',
          icon: ShieldCheck,
          show: Boolean(user?.is_platform_admin),
        },
      ],
    },
  ]

  const renderNav = (onSelect) => (
    <div className="py-3 px-2">
      {activeTenant && (
        <div className="px-2 pb-3 mb-2 border-bottom">
          <div className="d-flex align-items-center gap-2">
            <div className="kim-icon-box kim-icon-emerald" style={{ width: 32, height: 32 }}>
              {isSmallBusiness ? <Store size={16} /> : <Building2 size={16} />}
            </div>
            <div className="overflow-hidden">
              <div className="fw-semibold small text-truncate text-dark">{activeTenant.business_name}</div>
              <div className="text-muted text-truncate" style={{ fontSize: '0.72rem' }}>
                {activeTenant.business_type.replace(/_/g, ' ')}
              </div>
            </div>
          </div>
        </div>
      )}
      {sections.map((sec) => {
        const visible = sec.items.filter((i) => i.show)
        if (visible.length === 0) return null
        return (
          <div key={sec.title} className="mb-1">
            {!isSmallBusiness && <div className="kim-nav-section">{sec.title}</div>}
            <Nav className="flex-column gap-1">
              {visible.map((item) => {
                const Icon = item.icon
                return (
                  <Nav.Link
                    key={item.to}
                    as={NavLink}
                    to={item.to}
                    end={item.end}
                    className="kim-nav-link"
                    onClick={() => onSelect && onSelect()}
                  >
                    <Icon size={16} strokeWidth={2} />
                    <span>{item.label}</span>
                  </Nav.Link>
                )
              })}
            </Nav>
          </div>
        )
      })}
    </div>
  )

  const currentTitle = ROUTE_TITLES[location.pathname] || 'Workspace'

  return (
    <div>
      <Navbar className="kim-topbar px-3">
        <Button
          variant="light"
          size="sm"
          className="d-md-none me-2 border"
          onClick={() => setMobileNavOpen(true)}
          aria-label="Open navigation menu"
        >
          <Menu size={18} />
        </Button>

        <Navbar.Brand className="fw-bold d-flex align-items-center gap-2 text-dark m-0">
          <KimBrandMark size={28} />
          <span>KIM</span>
          <Badge bg="light" text="dark" className="border fw-normal d-none d-sm-inline" style={{ fontSize: '0.7rem' }}>
            Inventory Intelligence
          </Badge>
        </Navbar.Brand>

        <div className="ms-auto d-flex align-items-center gap-2 flex-wrap">
          {tenants.length > 1 && (
            <Form.Select
              size="sm"
              style={{ width: 'auto', maxWidth: 180 }}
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
              style={{ width: 'auto', maxWidth: 220 }}
              value={activeLocation?.id || ''}
              onChange={(e) => setActiveLocationId(e.target.value)}
              aria-label="Select operating location"
            >
              {activeTenant.locations.map((loc) => (
                <option key={loc.id} value={loc.id}>
                  {loc.location_name} ({loc.location_type.replace(/_/g, ' ')})
                </option>
              ))}
            </Form.Select>
          )}
          {isSmallBusiness && activeLocation && (
            <Badge bg="success" className="fw-medium">
              {activeLocation.location_name}
            </Badge>
          )}

          <Dropdown align="end">
            <Dropdown.Toggle variant="light" size="sm" className="border d-inline-flex align-items-center gap-2">
              <User size={14} />
              <span className="d-none d-sm-inline small fw-medium">{user?.full_name}</span>
            </Dropdown.Toggle>
            <Dropdown.Menu className="shadow-sm border small">
              <Dropdown.Header>
                <div className="fw-semibold text-dark">{user?.full_name}</div>
                <div className="text-muted" style={{ fontSize: '0.72rem' }}>{user?.email}</div>
              </Dropdown.Header>
              {activeTenant && (
                <Dropdown.Item as={Link} to="/app/settings" className="d-flex align-items-center gap-2">
                  <Settings size={14} /> Settings
                </Dropdown.Item>
              )}
              <Dropdown.Divider />
              <Dropdown.Item onClick={handleLogout} className="text-danger d-flex align-items-center gap-2">
                <LogOut size={14} /> Sign Out
              </Dropdown.Item>
            </Dropdown.Menu>
          </Dropdown>
        </div>
      </Navbar>

      <Offcanvas show={mobileNavOpen} onHide={() => setMobileNavOpen(false)} placement="start" style={{ width: 265 }}>
        <Offcanvas.Header closeButton className="border-bottom">
          <Offcanvas.Title className="fw-bold fs-6">KIM Navigation</Offcanvas.Title>
        </Offcanvas.Header>
        <Offcanvas.Body className="p-0">{renderNav(() => setMobileNavOpen(false))}</Offcanvas.Body>
      </Offcanvas>

      <Container fluid>
        <Row>
          <Col md={3} lg={2} className="kim-sidebar d-none d-md-block p-0">
            {renderNav()}
          </Col>
          <Col md={9} lg={10} className="p-3 p-md-4">
            <Breadcrumb className="small mb-2">
              <Breadcrumb.Item linkAs={Link} linkProps={{ to: '/app' }}>
                {activeTenant?.business_name || 'KIM'}
              </Breadcrumb.Item>
              <Breadcrumb.Item active>{currentTitle}</Breadcrumb.Item>
            </Breadcrumb>
            {children}
          </Col>
        </Row>
      </Container>
    </div>
  )
}
