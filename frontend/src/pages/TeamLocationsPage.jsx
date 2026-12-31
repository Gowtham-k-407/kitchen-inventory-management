import { useCallback, useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Form, Row } from 'react-bootstrap'
import { MapPin, Shield, ShieldCheck, UserPlus, Users } from 'lucide-react'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { DataTable } from '../components/ui/DataTable'
import { ConfirmDialog, LoadingSkeleton, PageHeader, StatusBadge } from '../components/ui/Primitives'
import { useToast } from '../components/ui/ToastProvider'

export function TeamRolesPage() {
  const { activeTenant, hasPermission } = useAuth()
  const { addToast } = useToast()
  const [members, setMembers] = useState([])
  const [roles, setRoles] = useState([])
  const [permissions, setPermissions] = useState([])
  const [auditLogs, setAuditLogs] = useState([])
  const [loading, setLoading] = useState(true)
  const [invite, setInvite] = useState({ email: '', role_id: '', scope_type: 'LOCATION', location_ids: [] })
  const [customRole, setCustomRole] = useState({ name: '', scope_type: 'LOCATION', permission_codes: [] })
  const [error, setError] = useState('')

  const loadData = useCallback(async () => {
    if (!activeTenant) return
    setLoading(true)
    try {
      const [mData, rData, pData, aData] = await Promise.all([
        apiRequest(`/api/v1/tenants/${activeTenant.id}/members`).catch(() => []),
        apiRequest(`/api/v1/tenants/${activeTenant.id}/roles`).catch(() => []),
        apiRequest('/api/v1/permissions').catch(() => []),
        hasPermission('audit.read')
          ? apiRequest(`/api/v1/tenants/${activeTenant.id}/audit-logs`).catch(() => [])
          : Promise.resolve([]),
      ])
      setMembers(mData)
      setRoles(rData)
      setPermissions(pData)
      setAuditLogs(aData)
      if (rData.length > 0 && !invite.role_id) {
        const defaultRole = rData.find((r) => r.name === 'MANAGER') || rData[0]
        setInvite((i) => ({
          ...i,
          role_id: defaultRole.id,
          scope_type: defaultRole.scope_type,
          location_ids: activeTenant.locations?.[0]?.id ? [activeTenant.locations[0].id] : [],
        }))
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [activeTenant, hasPermission, invite.role_id])

  useEffect(() => {
    loadData()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const handleInvite = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const selectedRole = roles.find((r) => r.id === invite.role_id)
      const res = await apiRequest(`/api/v1/tenants/${activeTenant.id}/invitations`, {
        method: 'POST',
        body: {
          email: invite.email,
          role_id: invite.role_id,
          scope_type: selectedRole?.scope_type || invite.scope_type,
          location_ids: selectedRole?.scope_type === 'LOCATION' ? invite.location_ids : [],
        },
      })
      addToast(
        `Invitation created for ${res.email}.` +
          (res.invitation_token ? ` Dev token: ${res.invitation_token}` : ''),
      )
      setInvite((i) => ({ ...i, email: '' }))
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCreateCustomRole = async (e) => {
    e.preventDefault()
    setError('')
    try {
      await apiRequest(`/api/v1/tenants/${activeTenant.id}/roles`, {
        method: 'POST',
        body: customRole,
      })
      setCustomRole({ name: '', scope_type: 'LOCATION', permission_codes: [] })
      addToast('Custom role created.')
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const togglePerm = (code) => {
    setCustomRole((cr) => ({
      ...cr,
      permission_codes: cr.permission_codes.includes(code)
        ? cr.permission_codes.filter((c) => c !== code)
        : [...cr.permission_codes, code],
    }))
  }

  return (
    <div>
      <PageHeader
        title="Team, Dynamic Roles & Audit Trail"
        subtitle="Invite staff, assign location-scoped roles, build custom permission sets, and review security events."
      />
      {error && <Alert variant="danger">{error}</Alert>}

      <Row className="g-3 mb-4">
        {hasPermission('users.manage') && (
          <Col lg={5}>
            <Card className="kim-card p-3 h-100">
              <div className="d-flex align-items-center gap-2 mb-3">
                <UserPlus size={17} style={{ color: 'var(--kim-emerald-800)' }} />
                <h6 className="fw-bold mb-0">Invite Team Member</h6>
              </div>
              <Form onSubmit={handleInvite}>
                <Form.Group className="mb-2">
                  <Form.Label className="small fw-medium">Email</Form.Label>
                  <Form.Control type="email" required value={invite.email} onChange={(e) => setInvite({ ...invite, email: e.target.value })} />
                </Form.Group>
                <Form.Group className="mb-2">
                  <Form.Label className="small fw-medium">Role</Form.Label>
                  <Form.Select value={invite.role_id} onChange={(e) => setInvite({ ...invite, role_id: e.target.value })}>
                    {roles.map((r) => (
                      <option key={r.id} value={r.id}>{r.name} ({r.scope_type})</option>
                    ))}
                  </Form.Select>
                </Form.Group>
                <Form.Group className="mb-3">
                  <Form.Label className="small fw-medium">Location (for location-scoped roles)</Form.Label>
                  <Form.Select
                    value={invite.location_ids[0] || ''}
                    onChange={(e) => setInvite({ ...invite, location_ids: e.target.value ? [e.target.value] : [] })}
                  >
                    {activeTenant?.locations?.map((l) => (
                      <option key={l.id} value={l.id}>{l.location_name}</option>
                    ))}
                  </Form.Select>
                </Form.Group>
                <Button type="submit" size="sm">Send Invitation</Button>
              </Form>
            </Card>
          </Col>
        )}

        {hasPermission('roles.manage') && (
          <Col lg={7}>
            <Card className="kim-card p-3 h-100">
              <div className="d-flex align-items-center gap-2 mb-3">
                <Shield size={17} style={{ color: 'var(--kim-emerald-800)' }} />
                <h6 className="fw-bold mb-0">Create Custom Role</h6>
              </div>
              <Form onSubmit={handleCreateCustomRole}>
                <Row className="g-2 mb-2">
                  <Col md={7}><Form.Control required placeholder="Role Name (e.g. ShiftSupervisor)" value={customRole.name} onChange={(e) => setCustomRole({ ...customRole, name: e.target.value })} /></Col>
                  <Col md={5}>
                    <Form.Select value={customRole.scope_type} onChange={(e) => setCustomRole({ ...customRole, scope_type: e.target.value })}>
                      <option value="LOCATION">LOCATION Scope</option>
                      <option value="TENANT">TENANT Scope</option>
                    </Form.Select>
                  </Col>
                </Row>
                <div className="border rounded p-2 mb-3 bg-light" style={{ maxHeight: 150, overflowY: 'auto' }}>
                  <Row>
                    {permissions
                      .filter((p) => p.allowed_scopes.includes(customRole.scope_type))
                      .map((p) => (
                        <Col sm={6} key={p.code}>
                          <Form.Check
                            type="checkbox"
                            id={`perm-${p.code}`}
                            label={<span className="small">{p.code}</span>}
                            checked={customRole.permission_codes.includes(p.code)}
                            onChange={() => togglePerm(p.code)}
                          />
                        </Col>
                      ))}
                  </Row>
                </div>
                <Button type="submit" size="sm" variant="outline-primary">Create Custom Role</Button>
              </Form>
            </Card>
          </Col>
        )}
      </Row>

      {loading ? (
        <LoadingSkeleton />
      ) : (
        <>
          <Card className="kim-card p-3 mb-4">
            <div className="d-flex align-items-center gap-2 mb-3">
              <Users size={17} style={{ color: 'var(--kim-emerald-800)' }} />
              <h6 className="fw-bold mb-0">Business Members</h6>
            </div>
            <DataTable
              columns={[
                { key: 'full_name', label: 'Name', render: (m) => <span className="fw-medium">{m.full_name}</span> },
                { key: 'email', label: 'Email' },
                { key: 'membership_status', label: 'Status', render: (m) => <StatusBadge status={m.membership_status} /> },
                {
                  key: 'roles',
                  label: 'Assigned Roles',
                  render: (m) => m.roles.map((r) => `${r.role_name} (${r.scope_type})`).join(', ') || '—',
                },
              ]}
              data={members}
              searchKeys={['full_name', 'email']}
              searchPlaceholder="Search members..."
            />
          </Card>

          {auditLogs.length > 0 && (
            <Card className="kim-card p-3">
              <h6 className="fw-bold mb-3">Security Audit Trail</h6>
              <DataTable
                columns={[
                  { key: 'created_at', label: 'Time', render: (a) => <span className="small text-muted">{new Date(a.created_at).toLocaleString()}</span> },
                  { key: 'action', label: 'Action', render: (a) => <Badge bg="dark">{a.action}</Badge> },
                  { key: 'target', label: 'Target', render: (a) => <span className="small">{a.target_type} ({a.target_id})</span> },
                ]}
                data={auditLogs}
                searchKeys={['action', 'target_type']}
                pageSize={8}
              />
            </Card>
          )}
        </>
      )}
    </div>
  )
}

export function LocationsPage() {
  const { activeTenant, refreshProfile } = useAuth()
  const { addToast } = useToast()
  const [form, setForm] = useState({ location_name: '', location_type: 'RESTAURANT', address: '' })
  const [error, setError] = useState('')

  const handleCreate = async (e) => {
    e.preventDefault()
    setError('')
    try {
      await apiRequest(`/api/v1/tenants/${activeTenant.id}/locations`, { method: 'POST', body: form })
      setForm({ location_name: '', location_type: 'RESTAURANT', address: '' })
      addToast('New operating location added.')
      await refreshProfile()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div>
      <PageHeader
        title="Locations & Branches"
        subtitle="Configure restaurants, cloud kitchens, and mobile outlets under your business tenant."
      />
      {error && <Alert variant="danger">{error}</Alert>}

      <Row className="g-3">
        <Col md={5}>
          <Card className="kim-card p-3">
            <div className="d-flex align-items-center gap-2 mb-3">
              <MapPin size={17} style={{ color: 'var(--kim-emerald-800)' }} />
              <h6 className="fw-bold mb-0">Add Location</h6>
            </div>
            <Form onSubmit={handleCreate}>
              <Form.Group className="mb-2">
                <Form.Label className="small fw-medium">Location Name</Form.Label>
                <Form.Control required value={form.location_name} onChange={(e) => setForm({ ...form, location_name: e.target.value })} />
              </Form.Group>
              <Form.Group className="mb-2">
                <Form.Label className="small fw-medium">Location Type</Form.Label>
                <Form.Select value={form.location_type} onChange={(e) => setForm({ ...form, location_type: e.target.value })}>
                  <option value="RESTAURANT">Restaurant Branch</option>
                  <option value="CLOUD_KITCHEN">Cloud Kitchen</option>
                  <option value="FOOD_TRUCK">Food Truck</option>
                  <option value="MOBILE_CART">Mobile Cart</option>
                  <option value="FOOD_STALL">Food Stall</option>
                </Form.Select>
              </Form.Group>
              <Form.Group className="mb-3">
                <Form.Label className="small fw-medium">Address</Form.Label>
                <Form.Control value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
              </Form.Group>
              <Button type="submit" size="sm">Create Location</Button>
            </Form>
          </Card>
        </Col>
        <Col md={7}>
          <Card className="kim-card p-3">
            <h6 className="fw-bold mb-3">Registered Locations</h6>
            <DataTable
              columns={[
                {
                  key: 'location_name',
                  label: 'Location',
                  render: (l) => (
                    <span className="fw-semibold">
                      {l.location_name} {l.is_primary && <Badge bg="success" className="ms-1">Primary</Badge>}
                    </span>
                  ),
                },
                { key: 'location_type', label: 'Type', render: (l) => l.location_type.replace(/_/g, ' ') },
                { key: 'status', label: 'Status', render: (l) => <StatusBadge status={l.status} /> },
              ]}
              data={activeTenant?.locations || []}
              searchKeys={['location_name', 'location_type']}
            />
          </Card>
        </Col>
      </Row>
    </div>
  )
}

export function PlatformAdminPage() {
  const { addToast } = useToast()
  const [tenants, setTenants] = useState([])
  const [targetTenant, setTargetTenant] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadTenants = async () => {
    setLoading(true)
    try {
      const data = await apiRequest('/api/v1/platform/tenants', { omitLocation: true })
      setTenants(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadTenants()
  }, [])

  const confirmToggleStatus = async () => {
    if (!targetTenant) return
    const next = targetTenant.status === 'ACTIVE' ? 'SUSPENDED' : 'ACTIVE'
    await apiRequest(`/api/v1/platform/tenants/${targetTenant.id}/status`, {
      method: 'PATCH',
      body: { status: next },
      omitLocation: true,
    })
    addToast(`Tenant ${targetTenant.business_name} set to ${next}.`, 'info')
    setTargetTenant(null)
    await loadTenants()
  }

  return (
    <div>
      <PageHeader
        title="Platform Administration"
        subtitle="Manage registered businesses, tenant status, and platform-wide oversight."
        badge="PLATFORM_ADMIN"
      />
      {error && <Alert variant="danger">{error}</Alert>}
      <Card className="kim-card p-3">
        <div className="d-flex align-items-center gap-2 mb-3">
          <ShieldCheck size={17} style={{ color: 'var(--kim-emerald-800)' }} />
          <h6 className="fw-bold mb-0">Registered Tenants</h6>
        </div>
        {loading ? (
          <LoadingSkeleton />
        ) : (
          <DataTable
            columns={[
              { key: 'business_name', label: 'Business', render: (t) => <span className="fw-semibold">{t.business_name}</span> },
              { key: 'business_type', label: 'Type', render: (t) => t.business_type.replace(/_/g, ' ') },
              { key: 'locations', label: 'Locations', className: 'tabular-nums', render: (t) => t.locations?.length || 0 },
              { key: 'status', label: 'Status', render: (t) => <StatusBadge status={t.status} /> },
              {
                key: 'actions',
                label: 'Action',
                render: (t) => (
                  <Button
                    size="sm"
                    variant={t.status === 'ACTIVE' ? 'outline-danger' : 'outline-success'}
                    onClick={() => setTargetTenant(t)}
                  >
                    {t.status === 'ACTIVE' ? 'Suspend' : 'Activate'}
                  </Button>
                ),
              },
            ]}
            data={tenants}
            searchKeys={['business_name', 'business_type', 'status']}
            searchPlaceholder="Search tenants..."
          />
        )}
      </Card>

      <ConfirmDialog
        show={Boolean(targetTenant)}
        title={targetTenant?.status === 'ACTIVE' ? 'Suspend Tenant' : 'Activate Tenant'}
        message={
          targetTenant
            ? `Are you sure you want to ${targetTenant.status === 'ACTIVE' ? 'suspend' : 'activate'} "${targetTenant.business_name}"?`
            : ''
        }
        confirmLabel={targetTenant?.status === 'ACTIVE' ? 'Suspend' : 'Activate'}
        confirmVariant={targetTenant?.status === 'ACTIVE' ? 'danger' : 'primary'}
        onConfirm={confirmToggleStatus}
        onCancel={() => setTargetTenant(null)}
      />
    </div>
  )
}
