import { useCallback, useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Row } from 'react-bootstrap'
import { AlertTriangle, CheckCircle2, ScanSearch, ShieldAlert, Tag } from 'lucide-react'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { DataTable } from '../components/ui/DataTable'
import { ConfirmDialog, EmptyState, LoadingSkeleton, PageHeader, StatusBadge } from '../components/ui/Primitives'
import { useToast } from '../components/ui/ToastProvider'

export function ExpiryPromotionsPage() {
  const { activeLocation, hasPermission } = useAuth()
  const { addToast } = useToast()
  const [alerts, setAlerts] = useState([])
  const [promos, setPromos] = useState([])
  const [loading, setLoading] = useState(true)
  const [scanning, setScanning] = useState(false)
  const [error, setError] = useState('')
  const [confirmAction, setConfirmAction] = useState(null)

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [a, p] = await Promise.all([
        apiRequest('/api/v1/expiry/alerts').catch(() => []),
        apiRequest('/api/v1/promotions/recommendations').catch(() => []),
      ])
      setAlerts(a)
      setPromos(p)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [activeLocation]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadData()
  }, [loadData])

  const handleScan = async () => {
    setError('')
    setScanning(true)
    try {
      const res = await apiRequest('/api/v1/expiry/scan', { method: 'POST', body: { warning_days: 5 } })
      addToast(`Scan complete: ${res.alerts.length} alerts, ${res.recommendations.length} promotion suggestions.`)
      await loadData()
    } catch (err) {
      setError(err.message)
    } finally {
      setScanning(false)
    }
  }

  const executePromoAction = async () => {
    if (!confirmAction) return
    setError('')
    try {
      await apiRequest(`/api/v1/promotions/recommendations/${confirmAction.promo.id}/${confirmAction.action}`, {
        method: 'POST',
        body: {},
      })
      addToast(`Promotion ${confirmAction.action}d successfully.`)
      setConfirmAction(null)
      await loadData()
    } catch (err) {
      setError(err.message)
      setConfirmAction(null)
    }
  }

  return (
    <div>
      <PageHeader
        title="Expiry Intelligence & Promotions"
        subtitle="Monitor expiring batches, protect food safety, and review manager-approved promotional offers."
        badge={activeLocation?.location_name}
        actions={
          hasPermission('promotion.recommend') && (
            <Button size="sm" onClick={handleScan} disabled={scanning} className="d-inline-flex align-items-center gap-1">
              <ScanSearch size={15} /> {scanning ? 'Scanning...' : 'Scan Expiry & Suggest Promos'}
            </Button>
          )
        }
      />

      {error && <Alert variant="danger">{error}</Alert>}

      {loading ? (
        <LoadingSkeleton />
      ) : (
        <Row className="g-3">
          <Col lg={5}>
            <Card className="kim-card p-3 h-100">
              <div className="d-flex align-items-center gap-2 mb-3">
                <AlertTriangle size={17} className="text-warning" />
                <h6 className="fw-bold mb-0">Batch Expiry Alerts</h6>
              </div>
              <DataTable
                columns={[
                  { key: 'ingredient_name', label: 'Ingredient', render: (a) => <span className="fw-medium">{a.ingredient_name}</span> },
                  { key: 'quantity', label: 'Qty', className: 'tabular-nums', render: (a) => `${a.quantity} ${a.unit}` },
                  { key: 'days_remaining', label: 'Days', className: 'tabular-nums' },
                  { key: 'alert_level', label: 'Level', render: (a) => <StatusBadge status={a.alert_level} /> },
                ]}
                data={alerts}
                pageSize={8}
                emptyTitle="No expiry alerts"
                emptyDescription="All active batches have safe remaining shelf life."
              />
              <div className="mt-3 p-2 rounded bg-light border small text-secondary d-flex align-items-start gap-2">
                <ShieldAlert size={16} className="text-danger flex-shrink-0 mt-1" />
                <span>
                  <strong>Food Safety Policy:</strong> Expired batches are flagged for disposal only and never included in promotion recommendations.
                </span>
              </div>
            </Card>
          </Col>

          <Col lg={7}>
            <Card className="kim-card p-3 h-100">
              <div className="d-flex align-items-center gap-2 mb-3">
                <Tag size={17} style={{ color: 'var(--kim-emerald-800)' }} />
                <h6 className="fw-bold mb-0">Promotion Recommendations</h6>
              </div>
              {promos.length === 0 ? (
                <EmptyState
                  title="No promotion recommendations yet"
                  description="Run an expiry scan to match expiring usable batches with popular dishes."
                />
              ) : (
                <div className="d-grid gap-3">
                  {promos.map((p) => (
                    <Card key={p.id} className="border bg-white shadow-none">
                      <Card.Body className="p-3">
                        <div className="d-flex justify-content-between align-items-start gap-2 mb-2">
                          <div>
                            <div className="fw-bold text-dark">{p.title}</div>
                            <div className="small text-secondary mt-1">{p.offer_description}</div>
                          </div>
                          <div className="text-end flex-shrink-0">
                            <StatusBadge status={p.status} />
                            {p.is_suggestion_only && (
                              <div className="text-muted mt-1" style={{ fontSize: '0.7rem' }}>
                                Suggestion Only
                              </div>
                            )}
                          </div>
                        </div>

                        <div className="p-2 rounded bg-light small mb-2">
                          {p.economics_calculable ? (
                            <span className="text-success fw-medium tabular-nums">
                              Est. Revenue: ${p.estimated_revenue} • Cost: ${p.estimated_promo_cost} • Margin: ${p.estimated_margin}
                            </span>
                          ) : (
                            <span className="text-muted">{p.economics_note}</span>
                          )}
                        </div>

                        <div className="d-flex gap-2 flex-wrap">
                          {p.status === 'RECOMMENDED' && hasPermission('promotion.recommend') && (
                            <Button
                              size="sm"
                              variant="outline-primary"
                              onClick={() => setConfirmAction({ promo: p, action: 'submit', label: 'Submit for Approval', variant: 'primary' })}
                            >
                              Submit for Approval
                            </Button>
                          )}
                          {(p.status === 'RECOMMENDED' || p.status === 'PENDING_APPROVAL') && hasPermission('promotion.recommendation.approve') && (
                            <>
                              <Button
                                size="sm"
                                variant="primary"
                                className="d-inline-flex align-items-center gap-1"
                                onClick={() => setConfirmAction({ promo: p, action: 'approve', label: 'Approve Promotion', variant: 'primary' })}
                              >
                                <CheckCircle2 size={14} /> Approve
                              </Button>
                              <Button
                                size="sm"
                                variant="outline-danger"
                                onClick={() => setConfirmAction({ promo: p, action: 'reject', label: 'Reject Promotion', variant: 'danger' })}
                              >
                                Reject
                              </Button>
                            </>
                          )}
                          {p.status === 'APPROVED' && hasPermission('promotion.recommendation.approve') && (
                            <Button
                              size="sm"
                              variant="success"
                              onClick={() => setConfirmAction({ promo: p, action: 'activate', label: 'Activate Promotion', variant: 'success' })}
                            >
                              Activate Offer
                            </Button>
                          )}
                        </div>
                      </Card.Body>
                    </Card>
                  ))}
                </div>
              )}
            </Card>
          </Col>
        </Row>
      )}

      <ConfirmDialog
        show={Boolean(confirmAction)}
        title={confirmAction?.label || 'Confirm Action'}
        message={confirmAction ? `Proceed to ${confirmAction.action} "${confirmAction.promo.title}"?` : ''}
        confirmLabel={confirmAction?.label || 'Confirm'}
        confirmVariant={confirmAction?.variant || 'primary'}
        onConfirm={executePromoAction}
        onCancel={() => setConfirmAction(null)}
      />
    </div>
  )
}
