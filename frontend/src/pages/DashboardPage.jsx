import { useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Row, Spinner, Table } from 'react-bootstrap'
import { Link } from 'react-router-dom'
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'

export function DashboardPage() {
  const { activeTenant, activeLocation, hasPermission, isSmallBusiness } = useAuth()
  const [summary, setSummary] = useState([])
  const [alerts, setAlerts] = useState([])
  const [promos, setPromos] = useState([])
  const [orders, setOrders] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!activeTenant) {
      setLoading(false)
      return
    }
    let cancelled = false
    async function load() {
      setLoading(true)
      setError('')
      try {
        const tasks = []
        tasks.push(
          hasPermission('inventory.read')
            ? apiRequest('/api/v1/inventory/summary').catch(() => [])
            : Promise.resolve([]),
        )
        tasks.push(
          hasPermission('expiry.read')
            ? apiRequest('/api/v1/expiry/alerts').catch(() => [])
            : Promise.resolve([]),
        )
        tasks.push(
          hasPermission('promotion.read')
            ? apiRequest('/api/v1/promotions/recommendations').catch(() => [])
            : Promise.resolve([]),
        )
        tasks.push(
          hasPermission('procurement.read')
            ? apiRequest('/api/v1/purchase-orders').catch(() => [])
            : Promise.resolve([]),
        )
        const [invData, alertData, promoData, poData] = await Promise.all(tasks)
        if (!cancelled) {
          setSummary(invData || [])
          setAlerts(alertData || [])
          setPromos(promoData || [])
          setOrders(poData || [])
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
  }, [activeTenant, activeLocation, hasPermission])

  if (loading) {
    return (
      <div className="py-5 text-center">
        <Spinner animation="border" />
      </div>
    )
  }

  const lowStock = summary.filter((s) => s.is_low_stock)
  const pendingPromos = promos.filter((p) => p.status === 'RECOMMENDED' || p.status === 'PENDING_APPROVAL')
  const pendingPOs = orders.filter((o) => o.status === 'PENDING_APPROVAL')
  const chartData = summary.slice(0, 8).map((item) => ({
    name: item.ingredient_name,
    usable: Number(item.usable_quantity),
    min: Number(item.min_threshold || 0),
  }))

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
        <div>
          <h3 className="fw-bold mb-0">
            {isSmallBusiness ? `${activeTenant?.business_name} — Quick Operations` : 'Operations Overview'}
          </h3>
          <div className="text-muted small">
            {activeLocation ? `Active location: ${activeLocation.location_name}` : 'Select a location'}
          </div>
        </div>
        <div className="d-flex gap-2">
          {hasPermission('inventory.consume') && (
            <Button as={Link} to="/app/inventory" variant="primary" size="sm">
              {isSmallBusiness ? 'Quick Stock / Usage' : 'Log Stock / Consumption'}
            </Button>
          )}
          {hasPermission('billing.import') && (
            <Button as={Link} to="/app/sales" variant="outline-primary" size="sm">
              Record Sales
            </Button>
          )}
        </div>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      <Row className="g-3 mb-4">
        <Col sm={6} lg={3}>
          <Card className="kim-stat-card p-3 bg-white">
            <div className="text-muted small">Tracked Ingredients</div>
            <div className="fs-3 fw-bold">{summary.length}</div>
          </Card>
        </Col>
        <Col sm={6} lg={3}>
          <Card className="kim-stat-card p-3 bg-white">
            <div className="text-muted small">Low-Stock Alerts</div>
            <div className="fs-3 fw-bold text-danger">{lowStock.length}</div>
          </Card>
        </Col>
        <Col sm={6} lg={3}>
          <Card className="kim-stat-card p-3 bg-white">
            <div className="text-muted small">Expiry Warnings</div>
            <div className="fs-3 fw-bold text-warning">{alerts.length}</div>
          </Card>
        </Col>
        <Col sm={6} lg={3}>
          <Card className="kim-stat-card p-3 bg-white">
            <div className="text-muted small">
              {isSmallBusiness ? 'Suggested Promos' : 'Pending Approvals (PO + Promo)'}
            </div>
            <div className="fs-3 fw-bold text-primary">
              {isSmallBusiness ? pendingPromos.length : pendingPromos.length + pendingPOs.length}
            </div>
          </Card>
        </Col>
      </Row>

      <Row className="g-3">
        <Col lg={7}>
          <Card className="kim-stat-card p-3 bg-white h-100">
            <h6 className="fw-bold mb-3">Usable Stock vs Minimum Threshold</h6>
            {chartData.length === 0 ? (
              <div className="text-muted small py-4 text-center">
                No inventory data yet. Add ingredients and receive stock batches to visualize levels.
              </div>
            ) : (
              <div style={{ width: '100%', height: 260 }}>
                <ResponsiveContainer>
                  <BarChart data={chartData}>
                    <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="usable" name="Usable Stock" fill="#0d6efd" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="min" name="Min Threshold" fill="#dc3545" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </Card>
        </Col>
        <Col lg={5}>
          <Card className="kim-stat-card p-3 bg-white h-100">
            <h6 className="fw-bold mb-3">Urgent Expiry & Low-Stock Items</h6>
            {alerts.length === 0 && lowStock.length === 0 ? (
              <div className="text-muted small py-4 text-center">No urgent alerts right now.</div>
            ) : (
              <Table size="sm" responsive className="mb-0">
                <thead>
                  <tr>
                    <th>Ingredient</th>
                    <th>Status</th>
                    <th>Qty</th>
                  </tr>
                </thead>
                <tbody>
                  {alerts.slice(0, 5).map((a) => (
                    <tr key={a.id}>
                      <td>{a.ingredient_name}</td>
                      <td>
                        <Badge bg={a.alert_level === 'EXPIRED' ? 'danger' : 'warning'} text={a.alert_level === 'EXPIRED' ? 'light' : 'dark'}>
                          {a.alert_level} ({a.days_remaining}d)
                        </Badge>
                      </td>
                      <td>{a.quantity} {a.unit}</td>
                    </tr>
                  ))}
                  {lowStock.slice(0, 5).map((l) => (
                    <tr key={`${l.location_id}-${l.ingredient_id}`}>
                      <td>{l.ingredient_name}</td>
                      <td><Badge bg="danger">LOW STOCK</Badge></td>
                      <td>{l.usable_quantity} {l.unit}</td>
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
