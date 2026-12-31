import { useCallback, useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Row, Table } from 'react-bootstrap'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'

export function ExpiryPromotionsPage() {
  const { activeLocation, hasPermission } = useAuth()
  const [alerts, setAlerts] = useState([])
  const [promos, setPromos] = useState([])
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const loadData = useCallback(async () => {
    try {
      const [a, p] = await Promise.all([
        apiRequest('/api/v1/expiry/alerts').catch(() => []),
        apiRequest('/api/v1/promotions/recommendations').catch(() => []),
      ])
      setAlerts(a)
      setPromos(p)
    } catch (err) {
      setError(err.message)
    }
  }, [activeLocation]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadData()
  }, [loadData])

  const handleScan = async () => {
    setError('')
    setSuccess('')
    try {
      const res = await apiRequest('/api/v1/expiry/scan', { method: 'POST', body: { warning_days: 5 } })
      setSuccess(`Scan complete: ${res.alerts.length} alerts, ${res.recommendations.length} promotion suggestions.`)
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleAction = async (id, action) => {
    setError('')
    try {
      await apiRequest(`/api/v1/promotions/recommendations/${id}/${action}`, { method: 'POST', body: {} })
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
        <h3 className="fw-bold mb-0">Expiry Intelligence & Promotions</h3>
        {hasPermission('promotion.recommend') && (
          <Button size="sm" onClick={handleScan}>
            Scan Expiry & Suggest Promos
          </Button>
        )}
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {success && <Alert variant="success">{success}</Alert>}

      <Row className="g-3">
        <Col lg={5}>
          <Card className="kim-stat-card p-3 bg-white h-100">
            <h6 className="fw-bold mb-3">Batch Expiry Alerts</h6>
            <Table size="sm" responsive>
              <thead><tr><th>Ingredient</th><th>Qty</th><th>Days Left</th><th>Level</th></tr></thead>
              <tbody>
                {alerts.map((a) => (
                  <tr key={a.id}>
                    <td>{a.ingredient_name}</td>
                    <td>{a.quantity} {a.unit}</td>
                    <td>{a.days_remaining}</td>
                    <td>
                      <Badge bg={a.alert_level === 'EXPIRED' ? 'danger' : a.alert_level === 'CRITICAL' ? 'warning' : 'info'}>
                        {a.alert_level}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </Table>
            <div className="text-muted small">
              Food-safety rule: Expired batches are flagged for disposal only and excluded from promotion offers.
            </div>
          </Card>
        </Col>

        <Col lg={7}>
          <Card className="kim-stat-card p-3 bg-white h-100">
            <h6 className="fw-bold mb-3">Promotion Recommendations</h6>
            {promos.length === 0 ? (
              <div className="text-muted small">No promotion recommendations generated yet.</div>
            ) : (
              promos.map((p) => (
                <Card key={p.id} className="mb-2 border">
                  <Card.Body className="p-3">
                    <div className="d-flex justify-content-between align-items-start gap-2">
                      <div>
                        <div className="fw-bold">{p.title}</div>
                        <div className="small text-secondary mb-1">{p.offer_description}</div>
                        <div className="small">
                          {p.economics_calculable ? (
                            <span className="text-success">
                              Est. Revenue: {p.estimated_revenue} | Cost: {p.estimated_promo_cost} | Margin: {p.estimated_margin}
                            </span>
                          ) : (
                            <span className="text-muted">{p.economics_note}</span>
                          )}
                        </div>
                      </div>
                      <div className="text-end">
                        <Badge bg={p.status === 'ACTIVE' || p.status === 'APPROVED' ? 'success' : p.status === 'REJECTED' ? 'danger' : 'warning'} text="dark">
                          {p.status}
                        </Badge>
                        {p.is_suggestion_only && <div className="text-muted" style={{ fontSize: '0.7rem' }}>Suggestion Only</div>}
                      </div>
                    </div>
                    <div className="d-flex gap-2 mt-2">
                      {p.status === 'RECOMMENDED' && hasPermission('promotion.recommend') && (
                        <Button size="sm" variant="outline-primary" onClick={() => handleAction(p.id, 'submit')}>Submit for Approval</Button>
                      )}
                      {(p.status === 'RECOMMENDED' || p.status === 'PENDING_APPROVAL') && hasPermission('promotion.recommendation.approve') && (
                        <>
                          <Button size="sm" variant="success" onClick={() => handleAction(p.id, 'approve')}>Approve</Button>
                          <Button size="sm" variant="outline-danger" onClick={() => handleAction(p.id, 'reject')}>Reject</Button>
                        </>
                      )}
                      {p.status === 'APPROVED' && hasPermission('promotion.recommendation.approve') && (
                        <Button size="sm" variant="primary" onClick={() => handleAction(p.id, 'activate')}>Activate</Button>
                      )}
                    </div>
                  </Card.Body>
                </Card>
              ))
            )}
          </Card>
        </Col>
      </Row>
    </div>
  )
}
