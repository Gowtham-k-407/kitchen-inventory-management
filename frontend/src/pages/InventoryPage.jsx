import { useCallback, useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Form, Row, Spinner, Tab, Table, Tabs } from 'react-bootstrap'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'

export function InventoryPage() {
  const { activeTenant, activeLocation, hasPermission, isSmallBusiness } = useAuth()
  const [summary, setSummary] = useState([])
  const [ingredients, setIngredients] = useState([])
  const [batches, setBatches] = useState([])
  const [movements, setMovements] = useState([])
  const [transfers, setTransfers] = useState([])
  const [search, setSearch] = useState('')
  const [lowOnly, setLowOnly] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const [newIng, setNewIng] = useState({ name: '', default_unit: 'kg', storage_info: '' })
  const [receiveForm, setReceiveForm] = useState({ ingredient_id: '', quantity: '', unit: 'kg', expiry_date: '', unit_cost: '' })
  const [consumeForm, setConsumeForm] = useState({ ingredient_id: '', quantity: '', unit: 'kg', reason: 'Kitchen preparation' })
  const [transferForm, setTransferForm] = useState({ source_location_id: '', destination_location_id: '', ingredient_id: '', quantity: '', unit: 'kg' })

  const loadAll = useCallback(async () => {
    if (!activeTenant) return
    setLoading(true)
    setError('')
    try {
      const [sumData, ingData, batchData, movData, trData] = await Promise.all([
        apiRequest(`/api/v1/inventory/summary?low_stock_only=${lowOnly}`),
        apiRequest('/api/v1/ingredients'),
        apiRequest('/api/v1/stock/batches'),
        apiRequest('/api/v1/stock/movements?limit=50'),
        isSmallBusiness ? Promise.resolve([]) : apiRequest('/api/v1/transfers').catch(() => []),
      ])
      setSummary(sumData)
      setIngredients(ingData)
      setBatches(batchData)
      setMovements(movData)
      setTransfers(trData)
      if (ingData.length > 0 && !receiveForm.ingredient_id) {
        setReceiveForm((f) => ({ ...f, ingredient_id: ingData[0].id, unit: ingData[0].default_unit }))
        setConsumeForm((f) => ({ ...f, ingredient_id: ingData[0].id, unit: ingData[0].default_unit }))
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [activeTenant, activeLocation, lowOnly, isSmallBusiness]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadAll()
  }, [loadAll])

  const handleCreateIngredient = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    try {
      await apiRequest('/api/v1/ingredients', { method: 'POST', body: newIng })
      setNewIng({ name: '', default_unit: 'kg', storage_info: '' })
      setSuccess('Ingredient created.')
      await loadAll()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleReceive = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    try {
      await apiRequest('/api/v1/stock/batches', {
        method: 'POST',
        body: {
          ...receiveForm,
          quantity: Number(receiveForm.quantity),
          expiry_date: receiveForm.expiry_date || null,
          unit_cost: receiveForm.unit_cost ? Number(receiveForm.unit_cost) : null,
        },
      })
      setReceiveForm((f) => ({ ...f, quantity: '', expiry_date: '', unit_cost: '' }))
      setSuccess('Stock batch received with audit movement.')
      await loadAll()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleConsume = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    try {
      await apiRequest('/api/v1/stock/consume', {
        method: 'POST',
        body: { ...consumeForm, quantity: Number(consumeForm.quantity) },
      })
      setConsumeForm((f) => ({ ...f, quantity: '' }))
      setSuccess('Stock consumed using FEFO (earliest-expiring non-expired batch first).')
      await loadAll()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCreateTransfer = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    try {
      await apiRequest('/api/v1/transfers', {
        method: 'POST',
        body: {
          source_location_id: transferForm.source_location_id,
          destination_location_id: transferForm.destination_location_id,
          items: [{ ingredient_id: transferForm.ingredient_id, quantity: Number(transferForm.quantity), unit: transferForm.unit }],
        },
      })
      setSuccess('Transfer requested.')
      await loadAll()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleTransferAction = async (id, action) => {
    setError('')
    try {
      await apiRequest(`/api/v1/transfers/${id}/${action}`, { method: 'POST' })
      await loadAll()
    } catch (err) {
      setError(err.message)
    }
  }

  const filteredSummary = summary.filter((s) =>
    s.ingredient_name.toLowerCase().includes(search.toLowerCase()),
  )

  return (
    <div>
      <h3 className="fw-bold mb-3">{isSmallBusiness ? 'Quick Stock & Usage' : 'Inventory & Batch Operations'}</h3>
      {error && <Alert variant="danger" dismissible onClose={() => setError('')}>{error}</Alert>}
      {success && <Alert variant="success" dismissible onClose={() => setSuccess('')}>{success}</Alert>}

      <Tabs defaultActiveKey="summary" className="mb-3">
        <Tab eventKey="summary" title="Stock Summary">
          <Card className="kim-stat-card p-3 bg-white">
            <Row className="g-2 mb-3 align-items-center">
              <Col md={5}>
                <Form.Control
                  placeholder="Search ingredients..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </Col>
              <Col md={4}>
                <Form.Check
                  type="switch"
                  label="Show low-stock only"
                  checked={lowOnly}
                  onChange={(e) => setLowOnly(e.target.checked)}
                />
              </Col>
            </Row>
            {loading ? (
              <Spinner animation="border" />
            ) : (
              <Table responsive hover size="sm">
                <thead>
                  <tr>
                    <th>Ingredient</th>
                    <th>Usable Stock</th>
                    <th>Expiring Soon</th>
                    <th>Expired</th>
                    <th>Min Threshold</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredSummary.map((row) => (
                    <tr key={`${row.location_id}-${row.ingredient_id}`}>
                      <td className="fw-semibold">{row.ingredient_name}</td>
                      <td>{row.usable_quantity} {row.unit}</td>
                      <td>{row.expiring_soon_quantity} {row.unit}</td>
                      <td className="text-danger">{row.expired_quantity} {row.unit}</td>
                      <td>{row.min_threshold ?? '—'}</td>
                      <td>
                        {row.is_low_stock ? <Badge bg="danger">LOW</Badge> : <Badge bg="success">OK</Badge>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            )}
          </Card>
        </Tab>

        <Tab eventKey="operations" title="Receive / Consume">
          <Row className="g-3">
            {hasPermission('inventory.create') && (
              <Col md={4}>
                <Card className="kim-stat-card p-3 bg-white h-100">
                  <h6 className="fw-bold">Add Ingredient</h6>
                  <Form onSubmit={handleCreateIngredient}>
                    <Form.Group className="mb-2">
                      <Form.Label className="small">Name</Form.Label>
                      <Form.Control required value={newIng.name} onChange={(e) => setNewIng({ ...newIng, name: e.target.value })} />
                    </Form.Group>
                    <Form.Group className="mb-2">
                      <Form.Label className="small">Unit</Form.Label>
                      <Form.Select value={newIng.default_unit} onChange={(e) => setNewIng({ ...newIng, default_unit: e.target.value })}>
                        <option value="kg">kg</option>
                        <option value="g">g</option>
                        <option value="l">l</option>
                        <option value="ml">ml</option>
                        <option value="pcs">pcs</option>
                        <option value="pkt">pkt</option>
                      </Form.Select>
                    </Form.Group>
                    <Form.Group className="mb-3">
                      <Form.Label className="small">Storage Notes</Form.Label>
                      <Form.Control value={newIng.storage_info} onChange={(e) => setNewIng({ ...newIng, storage_info: e.target.value })} />
                    </Form.Group>
                    <Button type="submit" size="sm" variant="outline-primary">Create Ingredient</Button>
                  </Form>
                </Card>
              </Col>
            )}

            {hasPermission('inventory.create') && (
              <Col md={4}>
                <Card className="kim-stat-card p-3 bg-white h-100">
                  <h6 className="fw-bold">Receive Stock Batch</h6>
                  <Form onSubmit={handleReceive}>
                    <Form.Group className="mb-2">
                      <Form.Label className="small">Ingredient</Form.Label>
                      <Form.Select value={receiveForm.ingredient_id} onChange={(e) => setReceiveForm({ ...receiveForm, ingredient_id: e.target.value })}>
                        {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name} ({i.default_unit})</option>)}
                      </Form.Select>
                    </Form.Group>
                    <Row className="g-2 mb-2">
                      <Col>
                        <Form.Control type="number" step="0.01" min="0.01" required placeholder="Qty" value={receiveForm.quantity} onChange={(e) => setReceiveForm({ ...receiveForm, quantity: e.target.value })} />
                      </Col>
                      <Col>
                        <Form.Select value={receiveForm.unit} onChange={(e) => setReceiveForm({ ...receiveForm, unit: e.target.value })}>
                          <option value="kg">kg</option><option value="g">g</option><option value="l">l</option><option value="ml">ml</option><option value="pcs">pcs</option><option value="pkt">pkt</option>
                        </Form.Select>
                      </Col>
                    </Row>
                    <Form.Group className="mb-2">
                      <Form.Label className="small">Expiry Date</Form.Label>
                      <Form.Control type="date" value={receiveForm.expiry_date} onChange={(e) => setReceiveForm({ ...receiveForm, expiry_date: e.target.value })} />
                    </Form.Group>
                    <Form.Group className="mb-3">
                      <Form.Label className="small">Unit Cost (optional)</Form.Label>
                      <Form.Control type="number" step="0.01" value={receiveForm.unit_cost} onChange={(e) => setReceiveForm({ ...receiveForm, unit_cost: e.target.value })} />
                    </Form.Group>
                    <Button type="submit" size="sm" variant="primary">Receive Batch</Button>
                  </Form>
                </Card>
              </Col>
            )}

            {hasPermission('inventory.consume') && (
              <Col md={4}>
                <Card className="kim-stat-card p-3 bg-white h-100">
                  <h6 className="fw-bold">Consume Stock (FEFO)</h6>
                  <Form onSubmit={handleConsume}>
                    <Form.Group className="mb-2">
                      <Form.Label className="small">Ingredient</Form.Label>
                      <Form.Select value={consumeForm.ingredient_id} onChange={(e) => setConsumeForm({ ...consumeForm, ingredient_id: e.target.value })}>
                        {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name} ({i.default_unit})</option>)}
                      </Form.Select>
                    </Form.Group>
                    <Row className="g-2 mb-2">
                      <Col>
                        <Form.Control type="number" step="0.01" min="0.01" required placeholder="Qty" value={consumeForm.quantity} onChange={(e) => setConsumeForm({ ...consumeForm, quantity: e.target.value })} />
                      </Col>
                      <Col>
                        <Form.Select value={consumeForm.unit} onChange={(e) => setConsumeForm({ ...consumeForm, unit: e.target.value })}>
                          <option value="kg">kg</option><option value="g">g</option><option value="l">l</option><option value="ml">ml</option><option value="pcs">pcs</option><option value="pkt">pkt</option>
                        </Form.Select>
                      </Col>
                    </Row>
                    <Form.Group className="mb-3">
                      <Form.Label className="small">Reason</Form.Label>
                      <Form.Control required minLength={3} value={consumeForm.reason} onChange={(e) => setConsumeForm({ ...consumeForm, reason: e.target.value })} />
                    </Form.Group>
                    <Button type="submit" size="sm" variant="warning">Consume via FEFO</Button>
                  </Form>
                </Card>
              </Col>
            )}
          </Row>
        </Tab>

        <Tab eventKey="batches" title="Batches & Movements">
          <Card className="kim-stat-card p-3 bg-white mb-3">
            <h6 className="fw-bold">Active Batches</h6>
            <Table size="sm" responsive>
              <thead>
                <tr><th>Ingredient</th><th>Remaining</th><th>Expiry</th><th>Unit Cost</th></tr>
              </thead>
              <tbody>
                {batches.map((b) => (
                  <tr key={b.id}>
                    <td>{b.ingredient_name}</td>
                    <td>{b.remaining_quantity} {b.unit}</td>
                    <td>{b.expiry_date || 'N/A'} {b.is_expired && <Badge bg="danger">EXPIRED</Badge>}</td>
                    <td>{b.unit_cost ?? '—'}</td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </Card>
          <Card className="kim-stat-card p-3 bg-white">
            <h6 className="fw-bold">Recent Audit Movements</h6>
            <Table size="sm" responsive>
              <thead>
                <tr><th>Time</th><th>Ingredient</th><th>Type</th><th>Qty</th><th>Reason</th></tr>
              </thead>
              <tbody>
                {movements.map((m) => (
                  <tr key={m.id}>
                    <td className="small text-muted">{new Date(m.created_at).toLocaleString()}</td>
                    <td>{m.ingredient_name}</td>
                    <td><Badge bg="secondary">{m.movement_type}</Badge></td>
                    <td>{m.quantity} {m.unit}</td>
                    <td>{m.reason}</td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </Card>
        </Tab>

        {!isSmallBusiness && (activeTenant?.locations?.length || 0) > 1 && (
          <Tab eventKey="transfers" title="Branch Transfers">
            <Card className="kim-stat-card p-3 bg-white mb-3">
              <h6 className="fw-bold">Request Stock Transfer</h6>
              <Form onSubmit={handleCreateTransfer}>
                <Row className="g-2">
                  <Col md={3}>
                    <Form.Select required value={transferForm.source_location_id} onChange={(e) => setTransferForm({ ...transferForm, source_location_id: e.target.value })}>
                      <option value="">Source Location</option>
                      {activeTenant?.locations?.map((l) => <option key={l.id} value={l.id}>{l.location_name}</option>)}
                    </Form.Select>
                  </Col>
                  <Col md={3}>
                    <Form.Select required value={transferForm.destination_location_id} onChange={(e) => setTransferForm({ ...transferForm, destination_location_id: e.target.value })}>
                      <option value="">Destination Location</option>
                      {activeTenant?.locations?.map((l) => <option key={l.id} value={l.id}>{l.location_name}</option>)}
                    </Form.Select>
                  </Col>
                  <Col md={3}>
                    <Form.Select required value={transferForm.ingredient_id} onChange={(e) => setTransferForm({ ...transferForm, ingredient_id: e.target.value })}>
                      <option value="">Ingredient</option>
                      {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
                    </Form.Select>
                  </Col>
                  <Col md={2}>
                    <Form.Control type="number" step="0.01" required placeholder="Qty" value={transferForm.quantity} onChange={(e) => setTransferForm({ ...transferForm, quantity: e.target.value })} />
                  </Col>
                  <Col md={1}>
                    <Button type="submit" size="sm">Request</Button>
                  </Col>
                </Row>
              </Form>
            </Card>
            <Card className="kim-stat-card p-3 bg-white">
              <Table size="sm" responsive>
                <thead>
                  <tr><th>Status</th><th>Items</th><th>Actions</th></tr>
                </thead>
                <tbody>
                  {transfers.map((t) => (
                    <tr key={t.id}>
                      <td><Badge bg="info">{t.status}</Badge></td>
                      <td>{t.items.map((i) => `${i.ingredient_name}: ${i.requested_quantity} ${i.unit}`).join(', ')}</td>
                      <td className="d-flex gap-1">
                        {t.status === 'REQUESTED' && <Button size="sm" variant="outline-primary" onClick={() => handleTransferAction(t.id, 'approve')}>Approve</Button>}
                        {t.status === 'APPROVED' && <Button size="sm" variant="outline-warning" onClick={() => handleTransferAction(t.id, 'dispatch')}>Dispatch</Button>}
                        {t.status === 'DISPATCHED' && <Button size="sm" variant="outline-success" onClick={() => handleTransferAction(t.id, 'receive')}>Confirm Receipt</Button>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            </Card>
          </Tab>
        )}
      </Tabs>
    </div>
  )
}
