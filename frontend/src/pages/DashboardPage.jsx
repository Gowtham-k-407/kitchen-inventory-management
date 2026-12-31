import { useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Row, Table } from 'react-bootstrap'
import { Link } from 'react-router-dom'
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ChefHat,
  Circle,
  ClipboardList,
  DollarSign,
  Package,
  PlusCircle,
  Receipt,
  ShieldCheck,
  TrendingUp,
} from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'
import {
  EmptyState,
  LoadingSkeleton,
  PageHeader,
  StatCard,
  StatusBadge,
  StockLevelBar,
} from '../components/ui/Primitives'

export function DashboardPage() {
  const { user, activeTenant, activeLocation, hasPermission, isSmallBusiness } = useAuth()
  const [summary, setSummary] = useState([])
  const [batches, setBatches] = useState([])
  const [alerts, setAlerts] = useState([])
  const [promos, setPromos] = useState([])
  const [orders, setOrders] = useState([])
  const [forecasts, setForecasts] = useState([])
  const [movements, setMovements] = useState([])
  const [platformTenants, setPlatformTenants] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const isPlatformOnly = Boolean(user?.is_platform_admin && !activeTenant)
  const isOwnerOrAdmin = hasPermission('location.manage') || hasPermission('roles.manage')
  const isCookOnly = !isOwnerOrAdmin && !hasPermission('procurement.approve') && !isSmallBusiness

  useEffect(() => {
    let cancelled = false
    async function load() {
      setLoading(true)
      setError('')
      try {
        if (isPlatformOnly) {
          const tData = await apiRequest('/api/v1/platform/tenants', { omitLocation: true }).catch(() => [])
          if (!cancelled) setPlatformTenants(tData || [])
          return
        }
        if (!activeTenant) return

        const [invData, batchData, alertData, promoData, poData, fcData, movData] = await Promise.all([
          hasPermission('inventory.read') ? apiRequest('/api/v1/inventory/summary').catch(() => []) : Promise.resolve([]),
          hasPermission('inventory.read') ? apiRequest('/api/v1/stock/batches').catch(() => []) : Promise.resolve([]),
          hasPermission('expiry.read') ? apiRequest('/api/v1/expiry/alerts').catch(() => []) : Promise.resolve([]),
          hasPermission('promotion.read') ? apiRequest('/api/v1/promotions/recommendations').catch(() => []) : Promise.resolve([]),
          hasPermission('procurement.read') ? apiRequest('/api/v1/purchase-orders').catch(() => []) : Promise.resolve([]),
          hasPermission('forecast.read') ? apiRequest('/api/v1/forecasts/runs').catch(() => []) : Promise.resolve([]),
          hasPermission('inventory.read') ? apiRequest('/api/v1/stock/movements?limit=6').catch(() => []) : Promise.resolve([]),
        ])
        if (!cancelled) {
          setSummary(invData || [])
          setBatches(batchData || [])
          setAlerts(alertData || [])
          setPromos(promoData || [])
          setOrders(poData || [])
          setForecasts(fcData || [])
          setMovements(movData || [])
        }
      } catch (err) {
        if (!cancelled) setError(err.message)
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    load()
    return () => {
      cancelled = true
    }
  }, [activeTenant, activeLocation, hasPermission, isPlatformOnly])

  if (loading) return <LoadingSkeleton />

  // 1. Platform Administrator Dashboard
  if (isPlatformOnly) {
    const activeCount = platformTenants.filter((t) => t.status === 'ACTIVE').length
    const totalLocs = platformTenants.reduce((acc, t) => acc + (t.locations?.length || 0), 0)
    return (
      <div>
        <PageHeader
          title="Platform Administration"
          subtitle="Cross-tenant oversight and operational health across KIM"
          badge="PLATFORM_ADMIN"
          actions={
            <Button as={Link} to="/app/platform" size="sm" variant="primary">
              Manage Tenants
            </Button>
          }
        />
        <Row className="g-3 mb-4">
          <Col sm={4}><StatCard title="Registered Businesses" value={platformTenants.length} icon={Building2} tone="emerald" /></Col>
          <Col sm={4}><StatCard title="Active Tenants" value={activeCount} icon={ShieldCheck} tone="sky" /></Col>
          <Col sm={4}><StatCard title="Operating Locations" value={totalLocs} icon={Package} tone="slate" /></Col>
        </Row>
      </div>
    )
  }

  const lowStock = summary.filter((s) => s.is_low_stock)
  const pendingPromos = promos.filter((p) => p.status === 'RECOMMENDED' || p.status === 'PENDING_APPROVAL')
  const pendingPOs = orders.filter((o) => o.status === 'PENDING_APPROVAL')
  const valuedBatches = batches.filter((b) => !b.is_expired && b.unit_cost !== null && b.unit_cost !== undefined)
  const inventoryValuation = valuedBatches.reduce(
    (sum, b) => sum + Number(b.remaining_quantity) * Number(b.unit_cost),
    0,
  )

  // 2. Pushcart / Small Business Simplified Dashboard
  if (isSmallBusiness) {
    return (
      <div>
        <PageHeader
          title={`${activeTenant?.business_name} — Stall Overview`}
          subtitle="Quick daily stock, usage, expiry alerts, and sales logging"
          badge={activeLocation?.location_name}
        />
        {error && <Alert variant="danger">{error}</Alert>}

        <Row className="g-3 mb-4">
          <Col xs={6} lg={3}><StatCard title="Ingredients" value={summary.length} icon={Package} tone="emerald" /></Col>
          <Col xs={6} lg={3}><StatCard title="Low Stock" value={lowStock.length} icon={AlertTriangle} tone={lowStock.length > 0 ? 'red' : 'emerald'} /></Col>
          <Col xs={6} lg={3}><StatCard title="Expiring Soon" value={alerts.length} icon={AlertTriangle} tone={alerts.length > 0 ? 'amber' : 'emerald'} /></Col>
          <Col xs={6} lg={3}><StatCard title="Promo Ideas" value={pendingPromos.length} icon={TrendingUp} tone="sky" /></Col>
        </Row>

        <Row className="g-3 mb-4">
          <Col sm={6} md={4}>
            <Card as={Link} to="/app/inventory" className="kim-stat-card p-3 text-decoration-none text-dark h-100">
              <div className="d-flex align-items-center gap-3">
                <div className="kim-icon-box kim-icon-emerald"><PlusCircle size={20} /></div>
                <div>
                  <div className="fw-bold small">Quick Stock &amp; Usage</div>
                  <div className="text-muted" style={{ fontSize: '0.75rem' }}>Add purchases or log prep usage</div>
                </div>
              </div>
            </Card>
          </Col>
          <Col sm={6} md={4}>
            <Card as={Link} to="/app/sales" className="kim-stat-card p-3 text-decoration-none text-dark h-100">
              <div className="d-flex align-items-center gap-3">
                <div className="kim-icon-box kim-icon-sky"><Receipt size={20} /></div>
                <div>
                  <div className="fw-bold small">Log Daily Sales</div>
                  <div className="text-muted" style={{ fontSize: '0.75rem' }}>Enter dishes sold today</div>
                </div>
              </div>
            </Card>
          </Col>
          <Col sm={6} md={4}>
            <Card as={Link} to="/app/expiry" className="kim-stat-card p-3 text-decoration-none text-dark h-100">
              <div className="d-flex align-items-center gap-3">
                <div className="kim-icon-box kim-icon-amber"><AlertTriangle size={20} /></div>
                <div>
                  <div className="fw-bold small">Check Expiry Alerts</div>
                  <div className="text-muted" style={{ fontSize: '0.75rem' }}>Prevent ingredient spoilage</div>
                </div>
              </div>
            </Card>
          </Col>
        </Row>

        <Card className="kim-card p-3">
          <h6 className="fw-bold mb-3">Current Stock Levels</h6>
          {summary.length === 0 ? (
            <EmptyState title="No ingredients tracked yet" description="Add your first ingredient in Quick Stock & Usage." />
          ) : (
            <Table responsive size="sm" className="kim-table mb-0">
              <thead><tr><th>Ingredient</th><th>Stock Level</th><th>Status</th></tr></thead>
              <tbody>
                {summary.slice(0, 8).map((s) => (
                  <tr key={`${s.location_id}-${s.ingredient_id}`}>
                    <td className="fw-medium">{s.ingredient_name}</td>
                    <td><StockLevelBar usable={s.usable_quantity} minThreshold={s.min_threshold} maxQuantity={s.max_threshold} unit={s.unit} /></td>
                    <td><StatusBadge status={s.is_low_stock ? 'LOW' : 'OK'} /></td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Card>
      </div>
    )
  }

  // 3. Cook Kitchen Dashboard
  if (isCookOnly) {
    return (
      <div>
        <PageHeader
          title="Kitchen Prep Overview"
          subtitle="Ingredient availability, FEFO consumption, recipes, and expiry warnings"
          badge={activeLocation?.location_name}
          actions={
            <>
              <Button as={Link} to="/app/inventory" size="sm" variant="primary">Log Consumption</Button>
              <Button as={Link} to="/app/recipes" size="sm" variant="outline-primary">View Recipes</Button>
            </>
          }
        />
        {error && <Alert variant="danger">{error}</Alert>}
        <Row className="g-3 mb-4">
          <Col sm={4}><StatCard title="Available Ingredients" value={summary.length} icon={Package} tone="emerald" /></Col>
          <Col sm={4}><StatCard title="Low-Stock Warnings" value={lowStock.length} icon={AlertTriangle} tone="red" /></Col>
          <Col sm={4}><StatCard title="Expiring Batches" value={alerts.length} icon={ChefHat} tone="amber" /></Col>
        </Row>
        <Card className="kim-card p-3">
          <h6 className="fw-bold mb-3">Kitchen Ingredient Availability</h6>
          {summary.length === 0 ? (
            <EmptyState title="No stock available" description="Ask your manager to receive initial ingredient batches." />
          ) : (
            <Table responsive size="sm" className="kim-table mb-0">
              <thead><tr><th>Ingredient</th><th>Usable Quantity</th><th>Expiring Soon</th><th>Status</th></tr></thead>
              <tbody>
                {summary.map((s) => (
                  <tr key={`${s.location_id}-${s.ingredient_id}`}>
                    <td className="fw-medium">{s.ingredient_name}</td>
                    <td><StockLevelBar usable={s.usable_quantity} minThreshold={s.min_threshold} maxQuantity={s.max_threshold} unit={s.unit} /></td>
                    <td className="tabular-nums">{s.expiring_soon_quantity} {s.unit}</td>
                    <td><StatusBadge status={s.is_low_stock ? 'LOW' : 'OK'} /></td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Card>
      </div>
    )
  }

  // 4. Business Owner & Branch Manager Dashboard
  const chartData = summary.slice(0, 8).map((item) => ({
    name: item.ingredient_name,
    usable: Number(item.usable_quantity),
    min: Number(item.min_threshold || 0),
  }))

  const latestForecast = forecasts[0]
  const branchCount = activeTenant?.locations?.length || 1

  return (
    <div>
      <PageHeader
        title={isOwnerOrAdmin ? 'Business Operations Overview' : 'Branch Operations Overview'}
        subtitle={
          isOwnerOrAdmin
            ? `Consolidated metrics across ${branchCount} location(s) • Viewing ${activeLocation?.location_name || 'all'}`
            : `Location-specific inventory, expiry, and procurement for ${activeLocation?.location_name || ''}`
        }
        badge={isOwnerOrAdmin ? 'Owner / Admin' : 'Branch Manager'}
        actions={
          <>
            {hasPermission('inventory.create') && (
              <Button as={Link} to="/app/inventory" size="sm" variant="primary" className="d-inline-flex align-items-center gap-1">
                <Package size={15} /> Receive / Consume
              </Button>
            )}
            {hasPermission('billing.import') && (
              <Button as={Link} to="/app/sales" size="sm" variant="outline-primary" className="d-inline-flex align-items-center gap-1">
                <Receipt size={15} /> Import Sales
              </Button>
            )}
          </>
        }
      />

      {error && <Alert variant="danger">{error}</Alert>}

      {summary.length === 0 && (
        <Card className="kim-card p-3 mb-4 border-success border-opacity-25" style={{ backgroundColor: 'var(--kim-emerald-50)' }}>
          <div className="d-flex justify-content-between align-items-center mb-2 flex-wrap gap-2">
            <h6 className="fw-bold mb-0 text-dark">Guided Workspace Setup</h6>
            <Badge bg="success">Getting Started</Badge>
          </div>
          <Row className="g-2 small">
            {[
              { done: true, label: '1. Business & Primary Location Created', to: '/app/locations' },
              { done: summary.length > 0, label: '2. Add Ingredients & Initial Stock', to: '/app/inventory' },
              { done: false, label: '3. Load Starter or Custom Recipes', to: '/app/recipes' },
              { done: forecasts.length > 0, label: '4. Import Sales & Run Forecast', to: '/app/sales' },
            ].map((step) => (
              <Col sm={6} lg={3} key={step.label}>
                <Link to={step.to} className="text-decoration-none text-dark d-flex align-items-center gap-2 p-2 rounded bg-white border">
                  {step.done ? <CheckCircle2 size={15} className="text-success flex-shrink-0" /> : <Circle size={15} className="text-muted flex-shrink-0" />}
                  <span>{step.label}</span>
                </Link>
              </Col>
            ))}
          </Row>
        </Card>
      )}

      <Row className="g-3 mb-4">
        <Col sm={6} xl={3}>
          <StatCard
            title="Tracked Ingredients"
            value={summary.length}
            subtitle={`${lowStock.length} below minimum threshold`}
            icon={Package}
            tone="emerald"
          />
        </Col>
        <Col sm={6} xl={3}>
          <StatCard
            title="Usable Stock Valuation"
            value={valuedBatches.length > 0 ? `$${inventoryValuation.toFixed(2)}` : '—'}
            subtitle={valuedBatches.length > 0 ? `From ${valuedBatches.length} costed batch(es)` : 'Add batch unit_cost to value'}
            icon={DollarSign}
            tone="sky"
          />
        </Col>
        <Col sm={6} xl={3}>
          <StatCard
            title="Expiry Alerts"
            value={alerts.length}
            subtitle={`${pendingPromos.length} promotion suggestion(s)`}
            icon={AlertTriangle}
            tone={alerts.length > 0 ? 'amber' : 'emerald'}
          />
        </Col>
        <Col sm={6} xl={3}>
          <StatCard
            title="Pending PO Approvals"
            value={pendingPOs.length}
            subtitle={`${orders.length} total purchase order(s)`}
            icon={ClipboardList}
            tone="slate"
          />
        </Col>
      </Row>

      <Row className="g-3 mb-4">
        <Col lg={7}>
          <Card className="kim-card p-3 h-100">
            <div className="d-flex justify-content-between align-items-center mb-3">
              <h6 className="fw-bold mb-0">Usable Stock vs Minimum Threshold</h6>
              {latestForecast && <StatusBadge status={latestForecast.data_sufficiency} />}
            </div>
            {chartData.length === 0 ? (
              <EmptyState
                title="No inventory chart data yet"
                description="Create ingredients and receive stock batches to visualize stock levels against thresholds."
              />
            ) : (
              <div style={{ width: '100%', height: 270 }}>
                <ResponsiveContainer>
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#475569' }} />
                    <YAxis tick={{ fontSize: 12, fill: '#475569' }} />
                    <Tooltip />
                    <Bar dataKey="usable" name="Usable Stock" fill="#065f46" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="min" name="Min Threshold" fill="#dc2626" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </Card>
        </Col>

        <Col lg={5}>
          <Card className="kim-card p-3 h-100">
            <h6 className="fw-bold mb-3">Urgent Alerts &amp; Recent Movements</h6>
            {alerts.length === 0 && lowStock.length === 0 && movements.length === 0 ? (
              <EmptyState title="No urgent operational alerts" description="All stock levels and expiry windows are healthy." />
            ) : (
              <Table size="sm" responsive className="kim-table mb-0">
                <thead><tr><th>Item</th><th>Status / Action</th><th>Qty</th></tr></thead>
                <tbody>
                  {alerts.slice(0, 4).map((a) => (
                    <tr key={a.id}>
                      <td className="fw-medium">{a.ingredient_name}</td>
                      <td><StatusBadge status={a.alert_level} label={`${a.alert_level} (${a.days_remaining}d)`} /></td>
                      <td className="tabular-nums">{a.quantity} {a.unit}</td>
                    </tr>
                  ))}
                  {lowStock.slice(0, 3).map((l) => (
                    <tr key={`${l.location_id}-${l.ingredient_id}`}>
                      <td className="fw-medium">{l.ingredient_name}</td>
                      <td><StatusBadge status="LOW" label="LOW STOCK" /></td>
                      <td className="tabular-nums">{l.usable_quantity} {l.unit}</td>
                    </tr>
                  ))}
                  {movements.slice(0, 3).map((m) => (
                    <tr key={m.id}>
                      <td className="text-muted small">{m.ingredient_name}</td>
                      <td><StatusBadge status="OPEN" label={m.movement_type} /></td>
                      <td className="tabular-nums">{m.quantity} {m.unit}</td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            )}
          </Card>
        </Col>
      </Row>
    </div>
  )
}
