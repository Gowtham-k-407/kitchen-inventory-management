import { Badge, Button, Card, Col, Modal, ProgressBar, Row } from 'react-bootstrap'
import { EmptyPantryIllustration } from './KitchenGraphics'

export function PageHeader({ title, subtitle, badge, actions }) {
  return (
    <div className="d-flex justify-content-between align-items-start align-items-md-center flex-column flex-md-row gap-3 mb-4">
      <div>
        <div className="d-flex align-items-center gap-2 flex-wrap">
          <h3 className="fw-bold mb-0 text-dark" style={{ letterSpacing: '-0.02em' }}>{title}</h3>
          {badge && (
            <Badge bg="light" text="dark" className="border fw-medium">
              {badge}
            </Badge>
          )}
        </div>
        {subtitle && <p className="text-muted small mb-0 mt-1">{subtitle}</p>}
      </div>
      {actions && <div className="d-flex gap-2 flex-wrap">{actions}</div>}
    </div>
  )
}

export function StatCard({ title, value, subtitle, icon: Icon, tone = 'emerald' }) {
  return (
    <Card className="kim-stat-card p-3 h-100">
      <div className="d-flex justify-content-between align-items-start gap-2">
        <div>
          <div className="text-muted small fw-medium">{title}</div>
          <div className="fs-3 fw-bold text-dark tabular-nums mt-1">{value}</div>
          {subtitle && <div className="text-muted mt-1" style={{ fontSize: '0.75rem' }}>{subtitle}</div>}
        </div>
        {Icon && (
          <div className={`kim-icon-box kim-icon-${tone}`}>
            <Icon size={18} />
          </div>
        )}
      </div>
    </Card>
  )
}

const STATUS_VARIANTS = {
  ACTIVE: { bg: 'success', text: 'light' },
  APPROVED: { bg: 'success', text: 'light' },
  RECEIVED: { bg: 'success', text: 'light' },
  COMPLETED: { bg: 'success', text: 'light' },
  SYNCED: { bg: 'success', text: 'light' },
  OK: { bg: 'success', text: 'light' },
  DATA_SUFFICIENT: { bg: 'success', text: 'light' },
  WARNING: { bg: 'warning', text: 'dark' },
  PENDING_APPROVAL: { bg: 'warning', text: 'dark' },
  RECOMMENDED: { bg: 'warning', text: 'dark' },
  LIMITED_DATA: { bg: 'warning', text: 'dark' },
  PARTIAL: { bg: 'warning', text: 'dark' },
  REQUESTED: { bg: 'info', text: 'dark' },
  DISPATCHED: { bg: 'info', text: 'dark' },
  SUBMITTED: { bg: 'info', text: 'dark' },
  OPEN: { bg: 'info', text: 'dark' },
  DRAFT: { bg: 'secondary', text: 'light' },
  EXPIRED: { bg: 'danger', text: 'light' },
  CRITICAL: { bg: 'danger', text: 'light' },
  LOW: { bg: 'danger', text: 'light' },
  REJECTED: { bg: 'danger', text: 'light' },
  FAILED: { bg: 'danger', text: 'light' },
  SUSPENDED: { bg: 'danger', text: 'light' },
  INSUFFICIENT_DATA: { bg: 'danger', text: 'light' },
}

export function StatusBadge({ status, label }) {
  const cfg = STATUS_VARIANTS[status] || { bg: 'secondary', text: 'light' }
  return (
    <Badge bg={cfg.bg} text={cfg.text} className="fw-medium">
      {label || String(status).replace(/_/g, ' ')}
    </Badge>
  )
}

export function StockLevelBar({ usable, minThreshold, maxQuantity, unit }) {
  const u = Number(usable || 0)
  const min = Number(minThreshold || 0)
  const max = Number(maxQuantity || (min > 0 ? min * 3 : Math.max(u * 1.5, 10)))
  const pct = max > 0 ? Math.min(100, Math.max(4, Math.round((u / max) * 100))) : 0
  const variant = min > 0 && u <= min ? 'danger' : min > 0 && u <= min * 1.5 ? 'warning' : 'success'

  return (
    <div style={{ minWidth: 120 }}>
      <div className="d-flex justify-content-between small tabular-nums mb-1">
        <span className="fw-semibold">{u} {unit}</span>
        {min > 0 && <span className="text-muted">min {min}</span>}
      </div>
      <ProgressBar now={pct} variant={variant} style={{ height: 6 }} />
    </div>
  )
}

export function EmptyState({ icon: Icon = null, title, description, action }) {
  return (
    <div className="text-center py-5 px-3">
      {Icon ? (
        <div className="kim-icon-box kim-icon-slate mb-3" style={{ width: 48, height: 48 }}>
          <Icon size={22} />
        </div>
      ) : (
        <EmptyPantryIllustration />
      )}
      <h6 className="fw-semibold text-dark mb-1">{title}</h6>
      {description && <p className="text-muted small mb-3 mx-auto" style={{ maxWidth: 420 }}>{description}</p>}
      {action}
    </div>
  )
}

export function LoadingSkeleton({ rows = 4 }) {
  return (
    <div className="py-2">
      <Row className="g-3 mb-3">
        {[1, 2, 3, 4].map((n) => (
          <Col sm={6} lg={3} key={n}>
            <div className="kim-skeleton" style={{ height: 92 }} />
          </Col>
        ))}
      </Row>
      {Array.from({ length: rows }).map((_, idx) => (
        <div key={idx} className="kim-skeleton mb-2" style={{ height: 40 }} />
      ))}
    </div>
  )
}

export function ConfirmDialog({ show, title, message, confirmLabel = 'Confirm', confirmVariant = 'danger', onConfirm, onCancel, loading = false }) {
  return (
    <Modal show={show} onHide={onCancel} centered>
      <Modal.Header closeButton className="border-bottom-0 pb-1">
        <Modal.Title className="fs-6 fw-bold">{title}</Modal.Title>
      </Modal.Header>
      <Modal.Body className="text-secondary small pt-1">{message}</Modal.Body>
      <Modal.Footer className="border-top-0 pt-1">
        <Button variant="outline-secondary" size="sm" onClick={onCancel} disabled={loading}>
          Cancel
        </Button>
        <Button variant={confirmVariant} size="sm" onClick={onConfirm} disabled={loading}>
          {loading ? 'Processing...' : confirmLabel}
        </Button>
      </Modal.Footer>
    </Modal>
  )
}
