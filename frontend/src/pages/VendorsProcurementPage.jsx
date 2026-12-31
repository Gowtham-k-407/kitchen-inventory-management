import { useCallback, useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Form, Row, Table } from 'react-bootstrap'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'

export function VendorsPage() {
  const { hasPermission } = useAuth()
  const [vendors, setVendors] = useState([])
  const [ingredients, setIngredients] = useState([])
  const [compareIngId, setCompareIngId] = useState('')
  const [comparisons, setComparisons] = useState([])
  const [newVendor, setNewVendor] = useState({ name: '', contact_phone: '', contact_email: '', delivery_schedule: '' })
  const [quote, setQuote] = useState({ vendor_id: '', ingredient_id: '', unit_price: '', unit: 'kg', min_order_quantity: '5', lead_time_days: '1' })
  const [error, setError] = useState('')

  const loadData = useCallback(async () => {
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

  return (
    <div>
      <h3 className="fw-bold mb-3">Vendor Management & Comparison</h3>
      {error && <Alert variant="danger">{error}</Alert>}

      <Row className="g-3 mb-4">
        {hasPermission('vendor.create') && (
          <Col md={6}>
            <Card className="kim-stat-card p-3 bg-white h-100">
              <h6 className="fw-bold">Add Vendor</h6>
              <Form onSubmit={handleCreateVendor}>
                <Row className="g-2">
                  <Col md={6}><Form.Control required placeholder="Vendor Name" value={newVendor.name} onChange={(e) => setNewVendor({ ...newVendor, name: e.target.value })} /></Col>
                  <Col md={6}><Form.Control placeholder="Phone" value={newVendor.contact_phone} onChange={(e) => setNewVendor({ ...newVendor, contact_phone: e.target.value })} /></Col>
                  <Col md={6}><Form.Control placeholder="Email" value={newVendor.contact_email} onChange={(e) => setNewVendor({ ...newVendor, contact_email: e.target.value })} /></Col>
                  <Col md={6}><Form.Control placeholder="Schedule (e.g. Mon/Thu)" value={newVendor.delivery_schedule} onChange={(e) => setNewVendor({ ...newVendor, delivery_schedule: e.target.value })} /></Col>
                </Row>
                <Button type="submit" size="sm" className="mt-2">Register Vendor</Button>
              </Form>
            </Card>
          </Col>
        )}

        {hasPermission('vendor.update') && (
          <Col md={6}>
            <Card className="kim-stat-card p-3 bg-white h-100">
              <h6 className="fw-bold">Update Vendor Ingredient Pricing</h6>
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
                <Button type="submit" size="sm" variant="outline-primary" className="mt-2">Save Quote</Button>
              </Form>
            </Card>
          </Col>
        )}
      </Row>

      <Card className="kim-stat-card p-3 bg-white mb-3">
        <div className="d-flex gap-2 align-items-center mb-3">
          <h6 className="fw-bold mb-0">Compare Vendors</h6>
          <Form.Select size="sm" style={{ width: 220 }} value={compareIngId} onChange={(e) => setCompareIngId(e.target.value)}>
            {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
          </Form.Select>
          <Button size="sm" onClick={handleCompare}>Compare</Button>
        </div>
        {comparisons.length > 0 && (
          <Table size="sm" responsive className="mb-0">
            <thead><tr><th>Vendor</th><th>Price</th><th>MOQ</th><th>Lead Days</th><th>Reliability</th><th>Score</th></tr></thead>
            <tbody>
              {comparisons.map((c) => (
                <tr key={c.vendor_id}>
                  <td className="fw-semibold">{c.vendor_name}</td>
                  <td>{c.unit_price}/{c.unit}</td>
                  <td>{c.min_order_quantity}</td>
                  <td>{c.lead_time_days}d</td>
                  <td>{c.reliability_score ? `${c.reliability_score}%` : 'No history'}</td>
                  <td><Badge bg="primary">{c.comparison_score}</Badge></td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Card>

      <Card className="kim-stat-card p-3 bg-white">
        <Table size="sm" responsive className="mb-0">
          <thead><tr><th>Vendor</th><th>Contact</th><th>Reliability</th><th>Supplied Items</th></tr></thead>
          <tbody>
            {vendors.map((v) => (
              <tr key={v.id}>
                <td className="fw-semibold">{v.name}</td>
                <td className="small">{v.contact_phone || v.contact_email || '—'}</td>
                <td>{v.reliability_score ? `${v.reliability_score}% (${v.completed_orders} orders)` : '—'}</td>
                <td className="small">{v.supplied_ingredients.map((si) => `${si.ingredient_name} (${si.unit_price}/${si.unit})`).join(', ') || 'None'}</td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Card>
    </div>
  )
}

export function ProcurementPage() {
  const { activeLocation, hasPermission } = useAuth()
  const [requisitions, setRequisitions] = useState([])
  const [orders, setOrders] = useState([])
  const [vendors, setVendors] = useState([])
  const [ingredients, setIngredients] = useState([])
  const [reqForm, setReqForm] = useState({ ingredient_id: '', requested_quantity: '', unit: 'kg' })
  const [poForm, setPoForm] = useState({ vendor_id: '', ingredient_id: '', ordered_quantity: '', unit: 'kg', unit_price: '' })
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const loadData = useCallback(async () => {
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
    }
  }, [activeLocation]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadData()
  }, [loadData])

  const handleGenerateFromForecast = async () => {
    setError('')
    try {
      const created = await apiRequest('/api/v1/requisitions/from-forecast', { method: 'POST' })
      setSuccess(`Generated ${created.length} requisition(s) from latest forecast shortages.`)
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
      setSuccess('Replenishment request submitted.')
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
      setSuccess('Draft purchase order created.')
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const handlePOAction = async (po, action) => {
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
        setSuccess(`PO ${po.po_number} received into Inventory Service!`)
      } else {
        await apiRequest(`/api/v1/purchase-orders/${po.id}/${action}`, { method: 'POST' })
      }
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
        <h3 className="fw-bold mb-0">Procurement & Purchase Orders</h3>
        {hasPermission('procurement.create') && (
          <Button size="sm" variant="outline-primary" onClick={handleGenerateFromForecast}>
            Import Forecast Shortages
          </Button>
        )}
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {success && <Alert variant="success">{success}</Alert>}

      <Row className="g-3 mb-4">
        <Col md={5}>
          <Card className="kim-stat-card p-3 bg-white h-100">
            <h6 className="fw-bold">Request Replenishment</h6>
            <Form onSubmit={handleCreateRequisition}>
              <Form.Select className="mb-2" value={reqForm.ingredient_id} onChange={(e) => setReqForm({ ...reqForm, ingredient_id: e.target.value })}>
                {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name} ({i.default_unit})</option>)}
              </Form.Select>
              <Row className="g-2 mb-2">
                <Col><Form.Control type="number" step="0.01" required placeholder="Qty" value={reqForm.requested_quantity} onChange={(e) => setReqForm({ ...reqForm, requested_quantity: e.target.value })} /></Col>
                <Col><Form.Select value={reqForm.unit} onChange={(e) => setReqForm({ ...reqForm, unit: e.target.value })}><option value="kg">kg</option><option value="l">l</option><option value="pcs">pcs</option></Form.Select></Col>
              </Row>
              <Button type="submit" size="sm">Submit Request</Button>
            </Form>
          </Card>
        </Col>

        {hasPermission('procurement.create') && (
          <Col md={7}>
            <Card className="kim-stat-card p-3 bg-white h-100">
              <h6 className="fw-bold">Create Purchase Order</h6>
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

      <Card className="kim-stat-card p-3 bg-white mb-3">
        <h6 className="fw-bold">Purchase Orders</h6>
        <Table size="sm" responsive>
          <thead><tr><th>PO #</th><th>Vendor</th><th>Total</th><th>Status</th><th>Actions</th></tr></thead>
          <tbody>
            {orders.map((po) => (
              <tr key={po.id}>
                <td className="fw-semibold">{po.po_number}</td>
                <td>{po.vendor_name}</td>
                <td>{po.total_amount}</td>
                <td><Badge bg="info">{po.status}</Badge></td>
                <td className="d-flex gap-1 flex-wrap">
                  {po.status === 'DRAFT' && <Button size="sm" variant="outline-primary" onClick={() => handlePOAction(po, 'submit')}>Submit</Button>}
                  {po.status === 'PENDING_APPROVAL' && hasPermission('procurement.approve') && <Button size="sm" variant="success" onClick={() => handlePOAction(po, 'approve')}>Approve</Button>}
                  {po.status === 'APPROVED' && hasPermission('procurement.approve') && <Button size="sm" variant="outline-dark" onClick={() => handlePOAction(po, 'dispatch')}>Mark Ordered (Manual)</Button>}
                  {po.status === 'SUBMITTED' && hasPermission('procurement.receive') && <Button size="sm" variant="primary" onClick={() => handlePOAction(po, 'receive')}>Verify & Receive Goods</Button>}
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Card>

      <Card className="kim-stat-card p-3 bg-white">
        <h6 className="fw-bold">Open Requisitions</h6>
        <Table size="sm" responsive className="mb-0">
          <thead><tr><th>Ingredient</th><th>Qty</th><th>Source</th><th>Status</th></tr></thead>
          <tbody>
            {requisitions.map((r) => (
              <tr key={r.id}>
                <td>{r.ingredient_name}</td>
                <td>{r.requested_quantity} {r.unit}</td>
                <td>{r.source_type}</td>
                <td><Badge bg="secondary">{r.status}</Badge></td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Card>
    </div>
  )
}
