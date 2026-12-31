import { useCallback, useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Form, Modal, Row } from 'react-bootstrap'
import { CheckCircle2, ClipboardList, Download, FileText, Scale, Truck } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { DataTable } from '../components/ui/DataTable'
import { ConfirmDialog, LoadingSkeleton, PageHeader, StatusBadge } from '../components/ui/Primitives'
import { useToast } from '../components/ui/ToastProvider'

export function VendorsPage() {
  const { hasPermission } = useAuth()
  const { addToast } = useToast()
  const [vendors, setVendors] = useState([])
  const [ingredients, setIngredients] = useState([])
  const [compareIngId, setCompareIngId] = useState('')
  const [comparisons, setComparisons] = useState([])
  const [loading, setLoading] = useState(true)
  const [newVendor, setNewVendor] = useState({ name: '', contact_phone: '', contact_email: '', delivery_schedule: '' })
  const [quote, setQuote] = useState({ vendor_id: '', ingredient_id: '', unit_price: '', unit: 'kg', min_order_quantity: '5', lead_time_days: '1' })
  const [error, setError] = useState('')

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [vData, iData] = await Promise.all([
        apiRequest('/api/v1/vendors'),
        apiRequest('/api/v1/ingredients').catch(() => []),
      ])
      setVendors(vData)
      setIngredients(iData)
      if (vData.length > 0 && !quote.vendor_id) setQuote((q) => ({ ...q, vendor_id: vData[0].id }))
      if (iData.length > 0 && !quote.ingredient_id) {
        setQuote((q) => ({ ...q, ingredient_id: iData[0].id, unit: iData[0].default_unit }))
        setCompareIngId(iData[0].id)
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [quote.vendor_id, quote.ingredient_id])

  useEffect(() => {
    loadData()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const handleCreateVendor = async (e) => {
    e.preventDefault()
    setError('')
    try {
      await apiRequest('/api/v1/vendors', { method: 'POST', body: newVendor })
      setNewVendor({ name: '', contact_phone: '', contact_email: '', delivery_schedule: '' })
      addToast('Vendor registered.')
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleSaveQuote = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const ing = ingredients.find((i) => i.id === quote.ingredient_id)
      await apiRequest(`/api/v1/vendors/${quote.vendor_id}/ingredients`, {
        method: 'PUT',
        body: {
          ingredient_id: quote.ingredient_id,
          ingredient_name: ing?.name || 'Ingredient',
          unit_price: Number(quote.unit_price),
          unit: quote.unit,
          min_order_quantity: Number(quote.min_order_quantity),
          lead_time_days: Number(quote.lead_time_days),
          is_available: true,
        },
      })
      setQuote((q) => ({ ...q, unit_price: '' }))
      addToast('Vendor ingredient quote updated.')
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCompare = async () => {
    if (!compareIngId) return
    try {
      const rows = await apiRequest(`/api/v1/vendors/compare?ingredient_id=${compareIngId}`)
      setComparisons(rows)
    } catch (err) {
      setError(err.message)
    }
  }

  const cmpChartData = comparisons.map((c) => ({
    name: c.vendor_name,
    score: Number(c.comparison_score),
    price: Number(c.unit_price),
  }))

  return (
    <div>
      <PageHeader
        title="Vendor Management & Comparison"
        subtitle="Manage supplier contacts, track price history, and compare quotes by price, MOQ, lead time, and reliability."
      />
      {error && <Alert variant="danger">{error}</Alert>}

      <Row className="g-3 mb-4">
        {hasPermission('vendor.create') && (
          <Col md={6}>
            <Card className="kim-card p-3 h-100">
              <div className="d-flex align-items-center gap-2 mb-3">
                <Truck size={17} style={{ color: 'var(--kim-emerald-800)' }} />
                <h6 className="fw-bold mb-0">Add Vendor</h6>
              </div>
              <Form onSubmit={handleCreateVendor}>
                <Row className="g-2">
                  <Col md={6}><Form.Control required placeholder="Vendor Name" value={newVendor.name} onChange={(e) => setNewVendor({ ...newVendor, name: e.target.value })} /></Col>
                  <Col md={6}><Form.Control placeholder="Phone" value={newVendor.contact_phone} onChange={(e) => setNewVendor({ ...newVendor, contact_phone: e.target.value })} /></Col>
                  <Col md={6}><Form.Control placeholder="Email" value={newVendor.contact_email} onChange={(e) => setNewVendor({ ...newVendor, contact_email: e.target.value })} /></Col>
                  <Col md={6}><Form.Control placeholder="Schedule (e.g. Mon/Thu)" value={newVendor.delivery_schedule} onChange={(e) => setNewVendor({ ...newVendor, delivery_schedule: e.target.value })} /></Col>
                </Row>
                <Button type="submit" size="sm" className="mt-3">Register Vendor</Button>
              </Form>
            </Card>
          </Col>
        )}

        {hasPermission('vendor.update') && (
          <Col md={6}>
            <Card className="kim-card p-3 h-100">
              <h6 className="fw-bold mb-3">Update Vendor Ingredient Pricing</h6>
              <Form onSubmit={handleSaveQuote}>
                <Row className="g-2">
                  <Col md={6}>
                    <Form.Select value={quote.vendor_id} onChange={(e) => setQuote({ ...quote, vendor_id: e.target.value })}>
                      {vendors.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
                    </Form.Select>
                  </Col>
                  <Col md={6}>
                    <Form.Select value={quote.ingredient_id} onChange={(e) => setQuote({ ...quote, ingredient_id: e.target.value })}>
                      {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
                    </Form.Select>
                  </Col>
                  <Col md={4}><Form.Control type="number" step="0.01" required placeholder="Price" value={quote.unit_price} onChange={(e) => setQuote({ ...quote, unit_price: e.target.value })} /></Col>
                  <Col md={4}><Form.Control type="number" step="0.01" placeholder="MOQ" value={quote.min_order_quantity} onChange={(e) => setQuote({ ...quote, min_order_quantity: e.target.value })} /></Col>
                  <Col md={4}><Form.Control type="number" placeholder="Lead Days" value={quote.lead_time_days} onChange={(e) => setQuote({ ...quote, lead_time_days: e.target.value })} /></Col>
                </Row>
                <Button type="submit" size="sm" variant="outline-primary" className="mt-3">Save Quote</Button>
              </Form>
            </Card>
          </Col>
        )}
      </Row>

      <Card className="kim-card p-3 mb-4">
        <div className="d-flex gap-2 align-items-center flex-wrap mb-3">
          <Scale size={17} style={{ color: 'var(--kim-emerald-800)' }} />
          <h6 className="fw-bold mb-0 me-auto">Compare Vendors by Ingredient</h6>
          <Form.Select size="sm" style={{ width: 220 }} value={compareIngId} onChange={(e) => setCompareIngId(e.target.value)}>
            {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
          </Form.Select>
          <Button size="sm" onClick={handleCompare}>Compare</Button>
        </div>
        {comparisons.length > 0 && (
          <Row className="g-3 align-items-center">
            <Col lg={7}>
              <DataTable
                columns={[
                  { key: 'vendor_name', label: 'Vendor', render: (c) => <span className="fw-semibold">{c.vendor_name}</span> },
                  { key: 'unit_price', label: 'Price', className: 'tabular-nums', render: (c) => `$${c.unit_price}/${c.unit}` },
                  { key: 'min_order_quantity', label: 'MOQ', className: 'tabular-nums' },
                  { key: 'lead_time_days', label: 'Lead', render: (c) => `${c.lead_time_days}d` },
                  { key: 'reliability_score', label: 'Reliability', render: (c) => (c.reliability_score ? `${c.reliability_score}%` : 'No history') },
                  { key: 'comparison_score', label: 'Score', render: (c) => <Badge bg="success">{c.comparison_score}</Badge> },
                ]}
                data={comparisons}
                pageSize={5}
              />
            </Col>
            <Col lg={5}>
              <div style={{ width: '100%', height: 210 }}>
                <ResponsiveContainer>
                  <BarChart data={cmpChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="score" name="Comparison Score" fill="#065f46" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Col>
          </Row>
        )}
      </Card>

      <Card className="kim-card p-3">
        {loading ? (
          <LoadingSkeleton />
        ) : (
          <DataTable
            columns={[
              { key: 'name', label: 'Vendor', render: (v) => <span className="fw-semibold">{v.name}</span> },
              { key: 'contact', label: 'Contact', render: (v) => <span className="small">{v.contact_phone || v.contact_email || '—'}</span> },
              {
                key: 'reliability_score',
                label: 'Reliability',
                render: (v) => (v.reliability_score ? `${v.reliability_score}% (${v.completed_orders} orders)` : '—'),
              },
              {
                key: 'supplied',
                label: 'Supplied Items',
                render: (v) => (
                  <span className="small text-secondary">
                    {v.supplied_ingredients.map((si) => `${si.ingredient_name} ($${si.unit_price}/${si.unit})`).join(', ') || 'None'}
                  </span>
                ),
              },
            ]}
            data={vendors}
            searchKeys={['name']}
            searchPlaceholder="Search vendors..."
            emptyTitle="No vendors registered"
          />
        )}
      </Card>
    </div>
  )
}

const PO_STEPS = ['DRAFT', 'PENDING_APPROVAL', 'APPROVED', 'SUBMITTED', 'RECEIVED']

function POTimeline({ status }) {
  if (status === 'REJECTED') return <StatusBadge status="REJECTED" />
  const activeIdx = PO_STEPS.indexOf(status)
  return (
    <div className="kim-stepper">
      {PO_STEPS.map((step, idx) => {
        const done = idx <= activeIdx
        return (
          <span
            key={step}
            className="d-inline-flex align-items-center gap-1 px-2 py-1 rounded border"
            style={{
              fontSize: '0.68rem',
              backgroundColor: done ? 'var(--kim-emerald-50)' : '#ffffff',
              borderColor: done ? 'var(--kim-emerald-600)' : 'var(--kim-slate-200)',
              color: done ? 'var(--kim-emerald-900)' : 'var(--kim-slate-500)',
              fontWeight: done ? 600 : 400,
            }}
          >
            <span className="kim-step-dot" style={{ backgroundColor: done ? 'var(--kim-emerald-700)' : 'var(--kim-slate-300)' }} />
            {step.replace('_', ' ')}
          </span>
        )
      })}
    </div>
  )
}

export function ProcurementPage() {
  const { activeLocation, hasPermission } = useAuth()
  const { addToast } = useToast()
  const [requisitions, setRequisitions] = useState([])
  const [orders, setOrders] = useState([])
  const [vendors, setVendors] = useState([])
  const [ingredients, setIngredients] = useState([])
  const [loading, setLoading] = useState(true)
  const [reqForm, setReqForm] = useState({ ingredient_id: '', requested_quantity: '', unit: 'kg' })
  const [poForm, setPoForm] = useState({ vendor_id: '', ingredient_id: '', ordered_quantity: '', unit: 'kg', unit_price: '' })
  const [exportModal, setExportModal] = useState(null)
  const [confirmPO, setConfirmPO] = useState(null)
  const [error, setError] = useState('')

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [reqData, poData, vData, iData] = await Promise.all([
        apiRequest('/api/v1/requisitions').catch(() => []),
        apiRequest('/api/v1/purchase-orders').catch(() => []),
        apiRequest('/api/v1/vendors').catch(() => []),
        apiRequest('/api/v1/ingredients').catch(() => []),
      ])
      setRequisitions(reqData)
      setOrders(poData)
      setVendors(vData)
      setIngredients(iData)
      if (iData.length > 0 && !reqForm.ingredient_id) {
        setReqForm((r) => ({ ...r, ingredient_id: iData[0].id, unit: iData[0].default_unit }))
        setPoForm((p) => ({ ...p, ingredient_id: iData[0].id, unit: iData[0].default_unit }))
      }
      if (vData.length > 0 && !poForm.vendor_id) {
        setPoForm((p) => ({ ...p, vendor_id: vData[0].id }))
      }
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [activeLocation]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadData()
  }, [loadData])

  const handleGenerateFromForecast = async () => {
    setError('')
    try {
      const created = await apiRequest('/api/v1/requisitions/from-forecast', { method: 'POST' })
      addToast(`Generated ${created.length} requisition(s) from forecast shortages.`)
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCreateRequisition = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const ing = ingredients.find((i) => i.id === reqForm.ingredient_id)
      await apiRequest('/api/v1/requisitions', {
        method: 'POST',
        body: {
          ingredient_id: reqForm.ingredient_id,
          ingredient_name: ing?.name || 'Ingredient',
          requested_quantity: Number(reqForm.requested_quantity),
          unit: reqForm.unit,
          source_type: 'COOK_REQUEST',
        },
      })
      setReqForm((r) => ({ ...r, requested_quantity: '' }))
      addToast('Replenishment request submitted.')
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCreatePO = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const vendor = vendors.find((v) => v.id === poForm.vendor_id)
      const ing = ingredients.find((i) => i.id === poForm.ingredient_id)
      await apiRequest('/api/v1/purchase-orders', {
        method: 'POST',
        body: {
          vendor_id: poForm.vendor_id,
          vendor_name: vendor?.name || 'Vendor',
          items: [
            {
              ingredient_id: poForm.ingredient_id,
              ingredient_name: ing?.name || 'Ingredient',
              ordered_quantity: Number(poForm.ordered_quantity),
              unit: poForm.unit,
              unit_price: Number(poForm.unit_price),
            },
          ],
        },
      })
      setPoForm((p) => ({ ...p, ordered_quantity: '', unit_price: '' }))
      addToast('Draft purchase order created.')
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const executePOAction = async () => {
    if (!confirmPO) return
    const { po, action } = confirmPO
    setError('')
    try {
      if (action === 'receive') {
        await apiRequest(`/api/v1/purchase-orders/${po.id}/receive`, {
          method: 'POST',
          body: {
            delivered_on_time: true,
            items: po.items.map((i) => ({ ingredient_id: i.ingredient_id, received_quantity: Number(i.ordered_quantity) })),
          },
        })
        addToast(`PO ${po.po_number} verified and received into Inventory!`)
      } else {
        await apiRequest(`/api/v1/purchase-orders/${po.id}/${action}`, { method: 'POST' })
        addToast(`PO ${po.po_number} updated (${action}).`)
      }
      setConfirmPO(null)
      await loadData()
    } catch (err) {
      setError(err.message)
      setConfirmPO(null)
    }
  }

  const handleOpenExport = async (po) => {
    try {
      const data = await apiRequest(`/api/v1/purchase-orders/${po.id}/export`)
      setExportModal(data)
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div>
      <PageHeader
        title="Procurement & Purchase Orders"
        subtitle="Convert forecast shortages into requisitions, approve purchase orders, and verify deliveries."
        badge={activeLocation?.location_name}
        actions={
          hasPermission('procurement.create') && (
            <Button size="sm" variant="outline-primary" className="d-inline-flex align-items-center gap-1" onClick={handleGenerateFromForecast}>
              <Download size={14} /> Import Forecast Shortages
            </Button>
          )
        }
      />

      {error && <Alert variant="danger">{error}</Alert>}

      <Row className="g-3 mb-4">
        <Col md={5}>
          <Card className="kim-card p-3 h-100">
            <div className="d-flex align-items-center gap-2 mb-3">
              <FileText size={17} style={{ color: 'var(--kim-emerald-800)' }} />
              <h6 className="fw-bold mb-0">Request Replenishment</h6>
            </div>
            <Form onSubmit={handleCreateRequisition}>
              <Form.Select className="mb-2" value={reqForm.ingredient_id} onChange={(e) => setReqForm({ ...reqForm, ingredient_id: e.target.value })}>
                {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name} ({i.default_unit})</option>)}
              </Form.Select>
              <Row className="g-2 mb-3">
                <Col><Form.Control type="number" step="0.01" required placeholder="Qty" value={reqForm.requested_quantity} onChange={(e) => setReqForm({ ...reqForm, requested_quantity: e.target.value })} /></Col>
                <Col><Form.Select value={reqForm.unit} onChange={(e) => setReqForm({ ...reqForm, unit: e.target.value })}><option value="kg">kg</option><option value="l">l</option><option value="pcs">pcs</option></Form.Select></Col>
              </Row>
              <Button type="submit" size="sm">Submit Request</Button>
            </Form>
          </Card>
        </Col>

        {hasPermission('procurement.create') && (
          <Col md={7}>
            <Card className="kim-card p-3 h-100">
              <div className="d-flex align-items-center gap-2 mb-3">
                <ClipboardList size={17} style={{ color: 'var(--kim-emerald-800)' }} />
                <h6 className="fw-bold mb-0">Create Purchase Order</h6>
              </div>
              <Form onSubmit={handleCreatePO}>
                <Row className="g-2">
                  <Col md={6}>
                    <Form.Select value={poForm.vendor_id} onChange={(e) => setPoForm({ ...poForm, vendor_id: e.target.value })}>
                      {vendors.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
                    </Form.Select>
                  </Col>
                  <Col md={6}>
                    <Form.Select value={poForm.ingredient_id} onChange={(e) => setPoForm({ ...poForm, ingredient_id: e.target.value })}>
                      {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
                    </Form.Select>
                  </Col>
                  <Col md={4}><Form.Control type="number" step="0.01" required placeholder="Qty" value={poForm.ordered_quantity} onChange={(e) => setPoForm({ ...poForm, ordered_quantity: e.target.value })} /></Col>
                  <Col md={4}><Form.Control type="number" step="0.01" required placeholder="Unit Price" value={poForm.unit_price} onChange={(e) => setPoForm({ ...poForm, unit_price: e.target.value })} /></Col>
                  <Col md={4}><Button type="submit" size="sm" className="w-100">Create Draft PO</Button></Col>
                </Row>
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
            <h6 className="fw-bold mb-3">Purchase Orders &amp; Status Timeline</h6>
            <DataTable
              columns={[
                { key: 'po_number', label: 'PO #', render: (po) => <span className="fw-semibold tabular-nums">{po.po_number}</span> },
                { key: 'vendor_name', label: 'Vendor' },
                { key: 'total_amount', label: 'Total', className: 'tabular-nums', render: (po) => `$${po.total_amount}` },
                { key: 'status', label: 'Workflow Progress', render: (po) => <POTimeline status={po.status} /> },
                {
                  key: 'actions',
                  label: 'Actions',
                  render: (po) => (
                    <div className="d-flex gap-1 flex-wrap">
                      {po.status === 'DRAFT' && (
                        <Button size="sm" variant="outline-primary" onClick={() => setConfirmPO({ po, action: 'submit', label: 'Submit PO for Approval' })}>
                          Submit
                        </Button>
                      )}
                      {po.status === 'PENDING_APPROVAL' && hasPermission('procurement.approve') && (
                        <Button size="sm" variant="primary" onClick={() => setConfirmPO({ po, action: 'approve', label: 'Approve Purchase Order' })}>
                          Approve
                        </Button>
                      )}
                      {po.status === 'APPROVED' && hasPermission('procurement.approve') && (
                        <Button size="sm" variant="outline-dark" onClick={() => setConfirmPO({ po, action: 'dispatch', label: 'Mark Ordered (Manual Export)' })}>
                          Mark Ordered
                        </Button>
                      )}
                      {po.status === 'SUBMITTED' && (
                        <Button size="sm" variant="outline-secondary" onClick={() => handleOpenExport(po)}>
                          Export
                        </Button>
                      )}
                      {po.status === 'SUBMITTED' && hasPermission('procurement.receive') && (
                        <Button size="sm" variant="success" className="d-inline-flex align-items-center gap-1" onClick={() => setConfirmPO({ po, action: 'receive', label: 'Verify & Receive Goods' })}>
                          <CheckCircle2 size={13} /> Receive Goods
                        </Button>
                      )}
                    </div>
                  ),
                },
              ]}
              data={orders}
              searchKeys={['po_number', 'vendor_name', 'status']}
              searchPlaceholder="Search POs..."
              emptyTitle="No purchase orders yet"
            />
          </Card>

          <Card className="kim-card p-3">
            <h6 className="fw-bold mb-3">Open Requisitions</h6>
            <DataTable
              columns={[
                { key: 'ingredient_name', label: 'Ingredient', render: (r) => <span className="fw-medium">{r.ingredient_name}</span> },
                { key: 'requested_quantity', label: 'Quantity', className: 'tabular-nums', render: (r) => `${r.requested_quantity} ${r.unit}` },
                { key: 'source_type', label: 'Source' },
                { key: 'status', label: 'Status', render: (r) => <StatusBadge status={r.status} /> },
              ]}
              data={requisitions}
              searchKeys={['ingredient_name', 'source_type']}
              pageSize={8}
              emptyTitle="No requisitions"
            />
          </Card>
        </>
      )}

      <ConfirmDialog
        show={Boolean(confirmPO)}
        title={confirmPO?.label || 'Confirm PO Action'}
        message={confirmPO ? `Proceed with "${confirmPO.label}" for ${confirmPO.po.po_number} (${confirmPO.po.vendor_name})?` : ''}
        confirmLabel="Confirm"
        confirmVariant="primary"
        onConfirm={executePOAction}
        onCancel={() => setConfirmPO(null)}
      />

      <Modal show={Boolean(exportModal)} onHide={() => setExportModal(null)} centered>
        <Modal.Header closeButton><Modal.Title className="fs-6 fw-bold">Manual Vendor Order Export — {exportModal?.po_number}</Modal.Title></Modal.Header>
        <Modal.Body className="small">
          <Alert variant="info" className="py-2">{exportModal?.note}</Alert>
          <div><strong>Vendor:</strong> {exportModal?.vendor_name}</div>
          <div className="mb-2"><strong>Total:</strong> ${exportModal?.total_amount}</div>
          <pre className="bg-light p-2 rounded border mb-0" style={{ fontSize: '0.75rem' }}>
            {JSON.stringify(exportModal?.items || [], null, 2)}
          </pre>
        </Modal.Body>
      </Modal>
    </div>
  )
}
