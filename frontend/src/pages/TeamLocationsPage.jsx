import { useCallback, useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Form, Row, Table } from 'react-bootstrap'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'

export function TeamRolesPage() {
  const { activeTenant, hasPermission } = useAuth()
  const [members, setMembers] = useState([])
  const [roles, setRoles] = useState([])
  const [permissions, setPermissions] = useState([])
  const [auditLogs, setAuditLogs] = useState([])
  const [invite, setInvite] = useState({ email: '', role_id: '', scope_type: 'LOCATION', location_ids: [] })
  const [customRole, setCustomRole] = useState({ name: '', scope_type: 'LOCATION', permission_codes: [] })
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const loadData = useCallback(async () => {
    if (!activeTenant) return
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
    }
  }, [activeTenant, hasPermission, invite.role_id])

  useEffect(() => {
    loadData()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const handleInvite = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')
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
      setSuccess(
        `Invitation created for ${res.email}.` +
          (res.invitation_token ? ` Share dev token: ${res.invitation_token}` : ''),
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
      setSuccess('Custom role created.')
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
      <h3 className="fw-bold mb-3">Team, Dynamic Roles & Audit Logs</h3>
      {error && <Alert variant="danger">{error}</Alert>}
      {success && <Alert variant="success">{success}</Alert>}

      <Row className="g-3 mb-4">
        {hasPermission('users.manage') && (
          <Col lg={5}>
            <Card className="kim-stat-card p-3 bg-white h-100">
              <h6 className="fw-bold">Invite Team Member</h6>
              <Form onSubmit={handleInvite}>
                <Form.Group className="mb-2">
                  <Form.Label className="small">Email</Form.Label>
                  <Form.Control type="email" required value={invite.email} onChange={(e) => setInvite({ ...invite, email: e.target.value })} />
                </Form.Group>
                <Form.Group className="mb-2">
                  <Form.Label className="small">Role</Form.Label>
                  <Form.Select value={invite.role_id} onChange={(e) => setInvite({ ...invite, role_id: e.target.value })}>
                    {roles.map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.name} ({r.scope_type})
                      </option>
                    ))}
                  </Form.Select>
                </Form.Group>
                <Form.Group className="mb-3">
                  <Form.Label className="small">Location (for location-scoped roles)</Form.Label>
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
            <Card className="kim-stat-card p-3 bg-white h-100">
              <h6 className="fw-bold">Create Custom Role</h6>
              <Form onSubmit={handleCreateCustomRole}>
                <Row className="g-2 mb-2">
                  <Col md={7}>
                    <Form.Control required placeholder="Role Name (e.g. ShiftSupervisor)" value={customRole.name} onChange={(e) => setCustomRole({ ...customRole, name: e.target.value })} />
                  </Col>
                  <Col md={5}>
                    <Form.Select value={customRole.scope_type} onChange={(e) => setCustomRole({ ...customRole, scope_type: e.target.value })}>
                      <option value="LOCATION">LOCATION Scope</option>
                      <option value="TENANT">TENANT Scope</option>
                    </Form.Select>
                  </Col>
                </Row>
                <div className="border rounded p-2 mb-2" style={{ maxHeight: 140, overflowY: 'auto' }}>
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

      <Card className="kim-stat-card p-3 bg-white mb-3">
        <h6 className="fw-bold">Business Members</h6>
        <Table size="sm" responsive className="mb-0">
          <thead><tr><th>Name</th><th>Email</th><th>Status</th><th>Roles</th></tr></thead>
          <tbody>
            {members.map((m) => (
              <tr key={m.user_id}>
                <td>{m.full_name}</td>
                <td>{m.email}</td>
                <td><Badge bg={m.membership_status === 'ACTIVE' ? 'success' : 'secondary'}>{m.membership_status}</Badge></td>
                <td>{m.roles.map((r) => `${r.role_name} (${r.scope_type})`).join(', ')}</td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Card>

      {auditLogs.length > 0 && (
        <Card className="kim-stat-card p-3 bg-white">
          <h6 className="fw-bold">Security Audit Trail</h6>
          <Table size="sm" responsive className="mb-0">
            <thead><tr><th>Time</th><th>Action</th><th>Target</th></tr></thead>
            <tbody>
              {auditLogs.slice(0, 15).map((a) => (
                <tr key={a.id}>
                  <td className="small text-muted">{new Date(a.created_at).toLocaleString()}</td>
                  <td><Badge bg="dark">{a.action}</Badge></td>
                  <td className="small">{a.target_type} ({a.target_id})</td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Card>
      )}
    </div>
  )
}

export function LocationsPage() {
  const { activeTenant, refreshProfile } = useAuth()
  const [form, setForm] = useState({ location_name: '', location_type: 'RESTAURANT', address: '' })
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const handleCreate = async (e) => {
    e.preventDefault()
    setError('')
    try {
      await apiRequest(`/api/v1/tenants/${activeTenant.id}/locations`, { method: 'POST', body: form })
      setForm({ location_name: '', location_type: 'RESTAURANT', address: '' })
      setSuccess('New operating location added.')
      await refreshProfile()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div>
      <h3 className="fw-bold mb-3">Locations & Branches</h3>
      {error && <Alert variant="danger">{error}</Alert>}
      {success && <Alert variant="success">{success}</Alert>}

      <Row className="g-3">
        <Col md={5}>
          <Card className="kim-stat-card p-3 bg-white">
            <h6 className="fw-bold">Add Location</h6>
            <Form onSubmit={handleCreate}>
              <Form.Group className="mb-2">
                <Form.Label className="small">Location Name</Form.Label>
                <Form.Control required value={form.location_name} onChange={(e) => setForm({ ...form, location_name: e.target.value })} />
              </Form.Group>
              <Form.Group className="mb-2">
                <Form.Label className="small">Location Type</Form.Label>
                <Form.Select value={form.location_type} onChange={(e) => setForm({ ...form, location_type: e.target.value })}>
                  <option value="RESTAURANT">Restaurant Branch</option>
                  <option value="CLOUD_KITCHEN">Cloud Kitchen</option>
                  <option value="FOOD_TRUCK">Food Truck</option>
                  <option value="MOBILE_CART">Mobile Cart</option>
                  <option value="FOOD_STALL">Food Stall</option>
                </Form.Select>
              </Form.Group>
              <Form.Group className="mb-3">
                <Form.Label className="small">Address</Form.Label>
                <Form.Control value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
              </Form.Group>
              <Button type="submit" size="sm">Create Location</Button>
            </Form>
          </Card>
        </Col>
        <Col md={7}>
          <Card className="kim-stat-card p-3 bg-white">
            <h6 className="fw-bold">Registered Locations</h6>
            <Table size="sm" responsive className="mb-0">
              <thead><tr><th>Name</th><th>Type</th><th>Status</th></tr></thead>
              <tbody>
                {(activeTenant?.locations || []).map((l) => (
                  <tr key={l.id}>
                    <td className="fw-semibold">{l.location_name} {l.is_primary && <Badge bg="primary">Primary</Badge>}</td>
                    <td>{l.location_type}</td>
                    <td><Badge bg="success">{l.status}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </Card>
        </Col>
      </Row>
    </div>
  )
}

export function PlatformAdminPage() {
  const [tenants, setTenants] = useState([])
  const [error, setError] = useState('')

  const loadTenants = async () => {
    try {
      const data = await apiRequest('/api/v1/platform/tenants', { omitLocation: true })
      setTenants(data)
    } catch (err) {
      setError(err.message)
    }
  }

  useEffect(() => {
    loadTenants()
  }, [])

  const toggleStatus = async (t) => {
    const next = t.status === 'ACTIVE' ? 'SUSPENDED' : 'ACTIVE'
    await apiRequest(`/api/v1/platform/tenants/${t.id}/status`, { method: 'PATCH', body: { status: next } })
    await loadTenants()
  }

  return (
    <div>
      <h3 className="fw-bold mb-3">Platform Administration</h3>
      {error && <Alert variant="danger">{error}</Alert>}
      <Card className="kim-stat-card p-3 bg-white">
        <Table size="sm" responsive className="mb-0">
          <thead><tr><th>Business</th><th>Type</th><th>Locations</th><th>Status</th><th>Action</th></tr></thead>
          <tbody>
            {tenants.map((t) => (
              <tr key={t.id}>
                <td className="fw-semibold">{t.business_name}</td>
                <td>{t.business_type}</td>
                <td>{t.locations?.length || 0}</td>
                <td><Badge bg={t.status === 'ACTIVE' ? 'success' : 'danger'}>{t.status}</Badge></td>
                <td>
                  <Button size="sm" variant="outline-secondary" onClick={() => toggleStatus(t)}>
                    {t.status === 'ACTIVE' ? 'Suspend' : 'Activate'}
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Card>
    </div>
  )
}
