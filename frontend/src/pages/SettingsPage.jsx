import { useState } from 'react'
import { Alert, Badge, Button, Card, Col, Form, Row } from 'react-bootstrap'
import { Save, Shield, Store } from 'lucide-react'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { PageHeader, StatusBadge } from '../components/ui/Primitives'
import { useToast } from '../components/ui/ToastProvider'

export function SettingsPage() {
  const { user, activeTenant, activeLocation, hasPermission, refreshProfile } = useAuth()
  const { addToast } = useToast()
  const [form, setForm] = useState({
    business_name: activeTenant?.business_name || '',
    contact_phone: activeTenant?.contact_phone || '',
    address: activeTenant?.address || '',
  })
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const canUpdateTenant = hasPermission('tenant.update')

  const handleSave = async (e) => {
    e.preventDefault()
    if (!activeTenant) return
    setError('')
    setSaving(true)
    try {
      await apiRequest(`/api/v1/tenants/${activeTenant.id}`, {
        method: 'PATCH',
        body: form,
        omitLocation: true,
      })
      await refreshProfile()
      addToast('Business settings updated.')
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Workspace Settings"
        subtitle="Manage your business profile, active operating context, and security details."
      />

      {error && <Alert variant="danger">{error}</Alert>}

      <Row className="g-3">
        <Col lg={7}>
          <Card className="kim-card p-4 h-100">
            <div className="d-flex align-items-center gap-2 mb-3">
              <Store size={18} style={{ color: 'var(--kim-emerald-800)' }} />
              <h6 className="fw-bold mb-0">Business Profile</h6>
            </div>
            <Form onSubmit={handleSave}>
              <Form.Group className="mb-3">
                <Form.Label className="small fw-medium">Business Name</Form.Label>
                <Form.Control
                  required
                  disabled={!canUpdateTenant}
                  value={form.business_name}
                  onChange={(e) => setForm({ ...form, business_name: e.target.value })}
                />
              </Form.Group>
              <Form.Group className="mb-3">
                <Form.Label className="small fw-medium">Contact Phone</Form.Label>
                <Form.Control
                  disabled={!canUpdateTenant}
                  value={form.contact_phone}
                  onChange={(e) => setForm({ ...form, contact_phone: e.target.value })}
                />
              </Form.Group>
              <Form.Group className="mb-3">
                <Form.Label className="small fw-medium">Business Address</Form.Label>
                <Form.Control
                  as="textarea"
                  rows={2}
                  disabled={!canUpdateTenant}
                  value={form.address}
                  onChange={(e) => setForm({ ...form, address: e.target.value })}
                />
              </Form.Group>
              {canUpdateTenant ? (
                <Button type="submit" size="sm" disabled={saving} className="d-inline-flex align-items-center gap-1">
                  <Save size={14} />
                  <span>{saving ? 'Saving...' : 'Save Business Settings'}</span>
                </Button>
              ) : (
                <div className="text-muted small">
                  Only the Business Owner (`tenant.update`) can modify organization settings.
                </div>
              )}
            </Form>
          </Card>
        </Col>

        <Col lg={5}>
          <Card className="kim-card p-4 h-100">
            <div className="d-flex align-items-center gap-2 mb-3">
              <Shield size={18} style={{ color: 'var(--kim-emerald-800)' }} />
              <h6 className="fw-bold mb-0">Active Session &amp; Context</h6>
            </div>
            <dl className="row small mb-0">
              <dt className="col-5 text-muted">Signed In As</dt>
              <dd className="col-7 fw-medium">{user?.full_name} ({user?.email})</dd>
              <dt className="col-5 text-muted">Business Type</dt>
              <dd className="col-7"><Badge bg="light" text="dark" className="border">{activeTenant?.business_type}</Badge></dd>
              <dt className="col-5 text-muted">Tenant Status</dt>
              <dd className="col-7"><StatusBadge status={activeTenant?.status || 'ACTIVE'} /></dd>
              <dt className="col-5 text-muted">Active Location</dt>
              <dd className="col-7">{activeLocation ? `${activeLocation.location_name} (${activeLocation.location_type})` : 'All / None'}</dd>
            </dl>
          </Card>
        </Col>
      </Row>
    </div>
  )
}
