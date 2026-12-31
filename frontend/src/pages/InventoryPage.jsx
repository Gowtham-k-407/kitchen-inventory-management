import { useCallback, useEffect, useState } from 'react'
import { Alert, Button, Card, Col, Form, Row, Tab, Tabs } from 'react-bootstrap'
import { ArrowRightLeft, History, Layers, Package, Plus, Trash2 } from 'lucide-react'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { DataTable } from '../components/ui/DataTable'
import {
  ConfirmDialog,
  LoadingSkeleton,
  PageHeader,
  StatusBadge,
  StockLevelBar,
} from '../components/ui/Primitives'
import { useToast } from '../components/ui/ToastProvider'

export function InventoryPage() {
  const { activeTenant, activeLocation, hasPermission, isSmallBusiness } = useAuth()
  const { addToast } = useToast()
  const [summary, setSummary] = useState([])
  const [ingredients, setIngredients] = useState([])
  const [batches, setBatches] = useState([])
  const [movements, setMovements] = useState([])
  const [transfers, setTransfers] = useState([])
  const [lowOnly, setLowOnly] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [disposeTarget, setDisposeTarget] = useState(null)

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
        apiRequest('/api/v1/stock/movements?limit=100'),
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
    try {
      await apiRequest('/api/v1/ingredients', { method: 'POST', body: newIng })
      setNewIng({ name: '', default_unit: 'kg', storage_info: '' })
      addToast('Ingredient added to catalogue.')
      await loadAll()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleReceive = async (e) => {
    e.preventDefault()
    setError('')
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
      addToast('Stock batch received with audit movement.')
      await loadAll()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleConsume = async (e) => {
    e.preventDefault()
    setError('')
    try {
      await apiRequest('/api/v1/stock/consume', {
        method: 'POST',
        body: { ...consumeForm, quantity: Number(consumeForm.quantity) },
      })
      setConsumeForm((f) => ({ ...f, quantity: '' }))
      addToast('Consumed stock in FEFO order.')
      await loadAll()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleConfirmDispose = async () => {
    if (!disposeTarget) return
    try {
      await apiRequest('/api/v1/stock/adjust', {
        method: 'POST',
        body: {
          ingredient_id: disposeTarget.ingredient_id,
          batch_id: disposeTarget.id,
          adjustment_type: 'WASTE_DISPOSAL',
          quantity: Number(disposeTarget.remaining_quantity),
          unit: disposeTarget.unit,
          reason: 'Expired or spoiled batch disposal',
        },
      })
      addToast('Batch disposed and recorded in audit ledger.', 'info')
      setDisposeTarget(null)
      await loadAll()
    } catch (err) {
      setError(err.message)
      setDisposeTarget(null)
    }
  }

  const handleCreateTransfer = async (e) => {
    e.preventDefault()
    setError('')
    try {
      await apiRequest('/api/v1/transfers', {
        method: 'POST',
        body: {
          source_location_id: transferForm.source_location_id,
          destination_location_id: transferForm.destination_location_id,
          items: [{ ingredient_id: transferForm.ingredient_id, quantity: Number(transferForm.quantity), unit: transferForm.unit }],
        },
      })
      addToast('Inter-branch transfer requested.')
      await loadAll()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleTransferAction = async (id, action) => {
    setError('')
    try {
      await apiRequest(`/api/v1/transfers/${id}/${action}`, { method: 'POST' })
      addToast(`Transfer ${action} completed.`)
      await loadAll()
    } catch (err) {
      setError(err.message)
    }
  }

  const summaryColumns = [
    { key: 'ingredient_name', label: 'Ingredient', render: (r) => <span className="fw-semibold text-dark">{r.ingredient_name}</span> },
    {
      key: 'usable_quantity',
      label: 'Stock Level',
      render: (r) => (
        <StockLevelBar usable={r.usable_quantity} minThreshold={r.min_threshold} maxQuantity={r.max_threshold} unit={r.unit} />
      ),
    },
    { key: 'expiring_soon_quantity', label: 'Expiring Soon', className: 'tabular-nums', render: (r) => `${r.expiring_soon_quantity} ${r.unit}` },
    {
      key: 'expired_quantity',
      label: 'Expired',
      className: 'tabular-nums',
      render: (r) => <span className={Number(r.expired_quantity) > 0 ? 'text-danger fw-semibold' : 'text-muted'}>{r.expired_quantity} {r.unit}</span>,
    },
    { key: 'is_low_stock', label: 'Status', render: (r) => <StatusBadge status={r.is_low_stock ? 'LOW' : 'OK'} /> },
  ]

  const batchColumns = [
    { key: 'ingredient_name', label: 'Ingredient', render: (b) => <span className="fw-medium">{b.ingredient_name}</span> },
    { key: 'remaining_quantity', label: 'Remaining', className: 'tabular-nums', render: (b) => `${b.remaining_quantity} / ${b.initial_quantity} ${b.unit}` },
    {
      key: 'expiry_date',
      label: 'Expiry',
      render: (b) => (
        <span className="d-inline-flex align-items-center gap-2">
          <span>{b.expiry_date || 'No expiry'}</span>
          {b.is_expired && <StatusBadge status="EXPIRED" />}
        </span>
      ),
    },
    { key: 'unit_cost', label: 'Unit Cost', className: 'tabular-nums', render: (b) => (b.unit_cost !== null ? `$${b.unit_cost}` : '—') },
    {
      key: 'actions',
      label: '',
      render: (b) =>
        hasPermission('inventory.adjust') && (
          <Button size="sm" variant="outline-danger" className="d-inline-flex align-items-center gap-1" onClick={() => setDisposeTarget(b)}>
            <Trash2 size={13} /> Dispose
          </Button>
        ),
    },
  ]

  const movementColumns = [
    { key: 'created_at', label: 'Timestamp', render: (m) => <span className="small text-muted">{new Date(m.created_at).toLocaleString()}</span> },
    { key: 'ingredient_name', label: 'Ingredient', render: (m) => <span className="fw-medium">{m.ingredient_name}</span> },
    { key: 'movement_type', label: 'Type', render: (m) => <StatusBadge status="OPEN" label={m.movement_type} /> },
    { key: 'quantity', label: 'Quantity', className: 'tabular-nums', render: (m) => `${m.quantity} ${m.unit}` },
    { key: 'reason', label: 'Reason' },
  ]

  return (
    <div>
      <PageHeader
        title={isSmallBusiness ? 'Quick Stock & Usage' : 'Inventory & Batch Operations'}
        subtitle="Batch-level FEFO tracking, auditable stock movements, and branch transfers."
        badge={activeLocation?.location_name}
      />

      {error && <Alert variant="danger" dismissible onClose={() => setError('')}>{error}</Alert>}

      <Tabs defaultActiveKey="summary" className="mb-3">
        <Tab eventKey="summary" title={<span className="d-inline-flex align-items-center gap-1"><Package size={15} /> Stock Summary</span>}>
          <Card className="kim-card p-3">
            {loading ? (
              <LoadingSkeleton />
            ) : (
              <DataTable
                columns={summaryColumns}
                data={summary}
                searchKeys={['ingredient_name']}
                searchPlaceholder="Filter ingredients..."
                emptyTitle="No inventory records yet"
                emptyDescription="Add ingredients and receive batches in the Receive / Consume tab."
                filterSlot={
                  <Form.Check
                    type="switch"
                    id="low-stock-filter"
                    label="Low-stock only"
                    checked={lowOnly}
                    onChange={(e) => setLowOnly(e.target.checked)}
                  />
                }
              />
            )}
          </Card>
        </Tab>

        <Tab eventKey="operations" title={<span className="d-inline-flex align-items-center gap-1"><Plus size={15} /> Receive / Consume</span>}>
          <Row className="g-3">
            {hasPermission('inventory.create') && (
              <Col md={4}>
                <Card className="kim-card p-3 h-100">
                  <h6 className="fw-bold mb-3">Add Ingredient</h6>
                  <Form onSubmit={handleCreateIngredient}>
                    <Form.Group className="mb-2">
                      <Form.Label className="small fw-medium">Name</Form.Label>
                      <Form.Control required value={newIng.name} onChange={(e) => setNewIng({ ...newIng, name: e.target.value })} />
                    </Form.Group>
                    <Form.Group className="mb-2">
                      <Form.Label className="small fw-medium">Default Unit</Form.Label>
                      <Form.Select value={newIng.default_unit} onChange={(e) => setNewIng({ ...newIng, default_unit: e.target.value })}>
                        <option value="kg">kg</option><option value="g">g</option><option value="l">l</option><option value="ml">ml</option><option value="pcs">pcs</option><option value="pkt">pkt</option>
                      </Form.Select>
                    </Form.Group>
                    <Form.Group className="mb-3">
                      <Form.Label className="small fw-medium">Storage Notes</Form.Label>
                      <Form.Control value={newIng.storage_info} onChange={(e) => setNewIng({ ...newIng, storage_info: e.target.value })} />
                    </Form.Group>
                    <Button type="submit" size="sm" variant="outline-primary">Create Ingredient</Button>
                  </Form>
                </Card>
              </Col>
            )}

            {hasPermission('inventory.create') && (
              <Col md={4}>
                <Card className="kim-card p-3 h-100">
                  <h6 className="fw-bold mb-3">Receive Stock Batch</h6>
                  <Form onSubmit={handleReceive}>
                    <Form.Group className="mb-2">
                      <Form.Label className="small fw-medium">Ingredient</Form.Label>
                      <Form.Select value={receiveForm.ingredient_id} onChange={(e) => setReceiveForm({ ...receiveForm, ingredient_id: e.target.value })}>
                        {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name} ({i.default_unit})</option>)}
                      </Form.Select>
                    </Form.Group>
                    <Row className="g-2 mb-2">
                      <Col><Form.Control type="number" step="0.01" min="0.01" required placeholder="Qty" value={receiveForm.quantity} onChange={(e) => setReceiveForm({ ...receiveForm, quantity: e.target.value })} /></Col>
                      <Col><Form.Select value={receiveForm.unit} onChange={(e) => setReceiveForm({ ...receiveForm, unit: e.target.value })}><option value="kg">kg</option><option value="g">g</option><option value="l">l</option><option value="ml">ml</option><option value="pcs">pcs</option><option value="pkt">pkt</option></Form.Select></Col>
                    </Row>
                    <Form.Group className="mb-2">
                      <Form.Label className="small fw-medium">Expiry Date</Form.Label>
                      <Form.Control type="date" value={receiveForm.expiry_date} onChange={(e) => setReceiveForm({ ...receiveForm, expiry_date: e.target.value })} />
                    </Form.Group>
                    <Form.Group className="mb-3">
                      <Form.Label className="small fw-medium">Unit Cost (optional)</Form.Label>
                      <Form.Control type="number" step="0.01" value={receiveForm.unit_cost} onChange={(e) => setReceiveForm({ ...receiveForm, unit_cost: e.target.value })} />
                    </Form.Group>
                    <Button type="submit" size="sm" variant="primary">Receive Batch</Button>
                  </Form>
                </Card>
              </Col>
            )}

            {hasPermission('inventory.consume') && (
              <Col md={4}>
                <Card className="kim-card p-3 h-100">
                  <h6 className="fw-bold mb-3">Consume Stock (FEFO)</h6>
                  <Form onSubmit={handleConsume}>
                    <Form.Group className="mb-2">
                      <Form.Label className="small fw-medium">Ingredient</Form.Label>
                      <Form.Select value={consumeForm.ingredient_id} onChange={(e) => setConsumeForm({ ...consumeForm, ingredient_id: e.target.value })}>
                        {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name} ({i.default_unit})</option>)}
                      </Form.Select>
                    </Form.Group>
                    <Row className="g-2 mb-2">
                      <Col><Form.Control type="number" step="0.01" min="0.01" required placeholder="Qty" value={consumeForm.quantity} onChange={(e) => setConsumeForm({ ...consumeForm, quantity: e.target.value })} /></Col>
                      <Col><Form.Select value={consumeForm.unit} onChange={(e) => setConsumeForm({ ...consumeForm, unit: e.target.value })}><option value="kg">kg</option><option value="g">g</option><option value="l">l</option><option value="ml">ml</option><option value="pcs">pcs</option><option value="pkt">pkt</option></Form.Select></Col>
                    </Row>
                    <Form.Group className="mb-3">
                      <Form.Label className="small fw-medium">Reason</Form.Label>
                      <Form.Control required minLength={3} value={consumeForm.reason} onChange={(e) => setConsumeForm({ ...consumeForm, reason: e.target.value })} />
                    </Form.Group>
                    <Button type="submit" size="sm" variant="warning">Consume via FEFO</Button>
                  </Form>
                </Card>
              </Col>
            )}
          </Row>
        </Tab>

        <Tab eventKey="batches" title={<span className="d-inline-flex align-items-center gap-1"><Layers size={15} /> Batches</span>}>
          <Card className="kim-card p-3">
            <DataTable
              columns={batchColumns}
              data={batches}
              searchKeys={['ingredient_name']}
              searchPlaceholder="Search batches by ingredient..."
              emptyTitle="No active batches"
            />
          </Card>
        </Tab>

        <Tab eventKey="movements" title={<span className="d-inline-flex align-items-center gap-1"><History size={15} /> Audit Ledger</span>}>
          <Card className="kim-card p-3">
            <DataTable
              columns={movementColumns}
              data={movements}
              searchKeys={['ingredient_name', 'movement_type', 'reason']}
              searchPlaceholder="Search stock movements..."
              emptyTitle="No stock movements recorded"
            />
          </Card>
        </Tab>

        {!isSmallBusiness && (activeTenant?.locations?.length || 0) > 1 && (
          <Tab eventKey="transfers" title={<span className="d-inline-flex align-items-center gap-1"><ArrowRightLeft size={15} /> Branch Transfers</span>}>
            <Card className="kim-card p-3 mb-3">
              <h6 className="fw-bold mb-3">Request Inter-Location Transfer</h6>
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
                  <Col md={2}><Form.Control type="number" step="0.01" required placeholder="Qty" value={transferForm.quantity} onChange={(e) => setTransferForm({ ...transferForm, quantity: e.target.value })} /></Col>
                  <Col md={1}><Button type="submit" size="sm" className="w-100">Send</Button></Col>
                </Row>
              </Form>
            </Card>
            <Card className="kim-card p-3">
              <DataTable
                columns={[
                  { key: 'status', label: 'Status', render: (t) => <StatusBadge status={t.status} /> },
                  { key: 'items', label: 'Items', render: (t) => t.items.map((i) => `${i.ingredient_name}: ${i.requested_quantity} ${i.unit}`).join(', ') },
                  {
                    key: 'actions',
                    label: 'Workflow Actions',
                    render: (t) => (
                      <div className="d-flex gap-1">
                        {t.status === 'REQUESTED' && <Button size="sm" variant="outline-primary" onClick={() => handleTransferAction(t.id, 'approve')}>Approve</Button>}
                        {t.status === 'APPROVED' && <Button size="sm" variant="outline-warning" onClick={() => handleTransferAction(t.id, 'dispatch')}>Dispatch</Button>}
                        {t.status === 'DISPATCHED' && <Button size="sm" variant="success" onClick={() => handleTransferAction(t.id, 'receive')}>Confirm Receipt</Button>}
                      </div>
                    ),
                  },
                ]}
                data={transfers}
                emptyTitle="No inter-branch transfers"
              />
            </Card>
          </Tab>
        )}
      </Tabs>

      <ConfirmDialog
        show={Boolean(disposeTarget)}
        title="Confirm Waste Disposal"
        message={
          disposeTarget
            ? `Record WASTE_DISPOSAL of ${disposeTarget.remaining_quantity} ${disposeTarget.unit} of ${disposeTarget.ingredient_name}? This creates an immutable audit movement.`
            : ''
        }
        confirmLabel="Dispose Batch"
        onConfirm={handleConfirmDispose}
        onCancel={() => setDisposeTarget(null)}
      />
    </div>
  )
}
