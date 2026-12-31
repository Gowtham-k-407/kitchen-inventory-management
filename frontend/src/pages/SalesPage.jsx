import { useCallback, useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Form, Row, Table } from 'react-bootstrap'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'

export function SalesPage() {
  const { activeLocation, hasPermission } = useAuth()
  const [sales, setSales] = useState([])
  const [jobs, setJobs] = useState([])
  const [manual, setManual] = useState({ sale_date: new Date().toISOString().slice(0, 10), dish_name: '', quantity_sold: '', unit_price: '' })
  const [csvText, setCsvText] = useState('sale_date,dish_name,quantity_sold,unit_price,external_reference\n')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const loadData = useCallback(async () => {
    try {
      const [s, j] = await Promise.all([
        apiRequest('/api/v1/sales?limit=50'),
        apiRequest('/api/v1/sales/import-jobs'),
      ])
      setSales(s)
      setJobs(j)
    } catch (err) {
      setError(err.message)
    }
  }, [activeLocation]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadData()
  }, [loadData])

  const handleManual = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    try {
      await apiRequest('/api/v1/sales/manual', {
        method: 'POST',
        body: {
          items: [
            {
              sale_date: manual.sale_date,
              dish_name: manual.dish_name,
              quantity_sold: Number(manual.quantity_sold),
              unit_price: manual.unit_price ? Number(manual.unit_price) : null,
            },
          ],
        },
      })
      setManual((m) => ({ ...m, dish_name: '', quantity_sold: '', unit_price: '' }))
      setSuccess('Manual sales record saved.')
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCsv = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    try {
      const job = await apiRequest('/api/v1/sales/import-csv', {
        method: 'POST',
        rawBody: true,
        headers: { 'Content-Type': 'text/csv' },
        body: csvText,
      })
      setSuccess(`CSV processed: ${job.imported_records} imported, ${job.duplicate_records} duplicates skipped, ${job.failed_records} failed.`)
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div>
      <h3 className="fw-bold mb-3">Billing, POS & Sales Ingestion</h3>
      {error && <Alert variant="danger">{error}</Alert>}
      {success && <Alert variant="success">{success}</Alert>}

      {hasPermission('billing.import') && (
        <Row className="g-3 mb-4">
          <Col md={5}>
            <Card className="kim-stat-card p-3 bg-white h-100">
              <h6 className="fw-bold">Manual Sales Entry</h6>
              <Form onSubmit={handleManual}>
                <Form.Group className="mb-2">
                  <Form.Label className="small">Sale Date</Form.Label>
                  <Form.Control type="date" required value={manual.sale_date} onChange={(e) => setManual({ ...manual, sale_date: e.target.value })} />
                </Form.Group>
                <Form.Group className="mb-2">
                  <Form.Label className="small">Dish Name</Form.Label>
                  <Form.Control required placeholder="e.g., Chicken Biryani" value={manual.dish_name} onChange={(e) => setManual({ ...manual, dish_name: e.target.value })} />
                </Form.Group>
                <Row className="g-2 mb-3">
                  <Col>
                    <Form.Control type="number" step="0.01" min="0.01" required placeholder="Qty Sold" value={manual.quantity_sold} onChange={(e) => setManual({ ...manual, quantity_sold: e.target.value })} />
                  </Col>
                  <Col>
                    <Form.Control type="number" step="0.01" placeholder="Unit Price" value={manual.unit_price} onChange={(e) => setManual({ ...manual, unit_price: e.target.value })} />
                  </Col>
                </Row>
                <Button type="submit" size="sm">Record Sale</Button>
              </Form>
            </Card>
          </Col>

          <Col md={7}>
            <Card className="kim-stat-card p-3 bg-white h-100">
              <h6 className="fw-bold">CSV Sales Import</h6>
              <Form onSubmit={handleCsv}>
                <Form.Control
                  as="textarea"
                  rows={5}
                  className="font-monospace small mb-2"
                  value={csvText}
                  onChange={(e) => setCsvText(e.target.value)}
                />
                <Button type="submit" size="sm" variant="outline-primary">Import CSV Records</Button>
              </Form>
            </Card>
          </Col>
        </Row>
      )}

      <Row className="g-3">
        <Col lg={5}>
          <Card className="kim-stat-card p-3 bg-white">
            <h6 className="fw-bold">Import Job History</h6>
            <Table size="sm" responsive>
              <thead><tr><th>Source</th><th>Status</th><th>Imported / Dup / Fail</th></tr></thead>
              <tbody>
                {jobs.map((j) => (
                  <tr key={j.id}>
                    <td>{j.source_type}</td>
                    <td><Badge bg={j.status === 'COMPLETED' ? 'success' : 'warning'}>{j.status}</Badge></td>
                    <td>{j.imported_records} / {j.duplicate_records} / {j.failed_records}</td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </Card>
        </Col>
        <Col lg={7}>
          <Card className="kim-stat-card p-3 bg-white">
            <h6 className="fw-bold">Normalized Sales Records</h6>
            <Table size="sm" responsive>
              <thead><tr><th>Date</th><th>Dish</th><th>Qty</th><th>Source</th></tr></thead>
              <tbody>
                {sales.map((s) => (
                  <tr key={s.id}>
                    <td>{s.sale_date}</td>
                    <td>{s.dish_name}</td>
                    <td>{s.quantity_sold}</td>
                    <td><Badge bg="secondary">{s.source_type}</Badge></td>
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
