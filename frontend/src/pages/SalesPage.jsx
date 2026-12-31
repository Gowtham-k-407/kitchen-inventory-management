import { useCallback, useEffect, useState } from 'react'
import { Alert, Button, Card, Col, Form, Row } from 'react-bootstrap'
import { FileSpreadsheet, PlusCircle, Receipt } from 'lucide-react'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { DataTable } from '../components/ui/DataTable'
import { LoadingSkeleton, PageHeader, StatusBadge } from '../components/ui/Primitives'
import { useToast } from '../components/ui/ToastProvider'

export function SalesPage() {
  const { activeLocation, hasPermission } = useAuth()
  const { addToast } = useToast()
  const [sales, setSales] = useState([])
  const [jobs, setJobs] = useState([])
  const [loading, setLoading] = useState(true)
  const [manual, setManual] = useState({
    sale_date: new Date().toISOString().slice(0, 10),
    dish_name: '',
    quantity_sold: '',
    unit_price: '',
  })
  const [csvText, setCsvText] = useState('sale_date,dish_name,quantity_sold,unit_price,external_reference\n')
  const [error, setError] = useState('')

  const loadData = useCallback(async () => {
    setLoading(true)
    try {
      const [s, j] = await Promise.all([
        apiRequest('/api/v1/sales?limit=200'),
        apiRequest('/api/v1/sales/import-jobs'),
      ])
      setSales(s)
      setJobs(j)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [activeLocation]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadData()
  }, [loadData])

  const handleManual = async (e) => {
    e.preventDefault()
    setError('')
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
      addToast('Manual sales record saved.')
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCsv = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const job = await apiRequest('/api/v1/sales/import-csv', {
        method: 'POST',
        rawBody: true,
        headers: { 'Content-Type': 'text/csv' },
        body: csvText,
      })
      addToast(
        `CSV processed: ${job.imported_records} imported, ${job.duplicate_records} duplicates skipped, ${job.failed_records} failed.`,
        job.failed_records > 0 ? 'info' : 'success',
      )
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div>
      <PageHeader
        title="Billing, POS & Sales Ingestion"
        subtitle="Import POS CSV exports or log manual sales to power accurate demand forecasting."
        badge={activeLocation?.location_name}
      />

      {error && <Alert variant="danger" dismissible onClose={() => setError('')}>{error}</Alert>}

      {hasPermission('billing.import') && (
        <Row className="g-3 mb-4">
          <Col md={5}>
            <Card className="kim-card p-3 h-100">
              <div className="d-flex align-items-center gap-2 mb-3">
                <PlusCircle size={17} style={{ color: 'var(--kim-emerald-800)' }} />
                <h6 className="fw-bold mb-0">Manual Sales Entry</h6>
              </div>
              <Form onSubmit={handleManual}>
                <Form.Group className="mb-2">
                  <Form.Label className="small fw-medium">Sale Date</Form.Label>
                  <Form.Control type="date" required value={manual.sale_date} onChange={(e) => setManual({ ...manual, sale_date: e.target.value })} />
                </Form.Group>
                <Form.Group className="mb-2">
                  <Form.Label className="small fw-medium">Dish Name</Form.Label>
                  <Form.Control required placeholder="e.g., Chicken Biryani" value={manual.dish_name} onChange={(e) => setManual({ ...manual, dish_name: e.target.value })} />
                </Form.Group>
                <Row className="g-2 mb-3">
                  <Col><Form.Control type="number" step="0.01" min="0.01" required placeholder="Qty Sold" value={manual.quantity_sold} onChange={(e) => setManual({ ...manual, quantity_sold: e.target.value })} /></Col>
                  <Col><Form.Control type="number" step="0.01" placeholder="Unit Price" value={manual.unit_price} onChange={(e) => setManual({ ...manual, unit_price: e.target.value })} /></Col>
                </Row>
                <Button type="submit" size="sm">Record Sale</Button>
              </Form>
            </Card>
          </Col>

          <Col md={7}>
            <Card className="kim-card p-3 h-100">
              <div className="d-flex align-items-center gap-2 mb-3">
                <FileSpreadsheet size={17} style={{ color: 'var(--kim-emerald-800)' }} />
                <h6 className="fw-bold mb-0">CSV Sales Import</h6>
              </div>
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

      {loading ? (
        <LoadingSkeleton />
      ) : (
        <Row className="g-3">
          <Col lg={5}>
            <Card className="kim-card p-3 h-100">
              <h6 className="fw-bold mb-3">Import Job History</h6>
              <DataTable
                columns={[
                  { key: 'source_type', label: 'Source' },
                  { key: 'status', label: 'Status', render: (j) => <StatusBadge status={j.status} /> },
                  {
                    key: 'counts',
                    label: 'Imp / Dup / Fail',
                    className: 'tabular-nums',
                    render: (j) => `${j.imported_records} / ${j.duplicate_records} / ${j.failed_records}`,
                  },
                ]}
                data={jobs}
                pageSize={6}
                emptyTitle="No import jobs yet"
              />
            </Card>
          </Col>
          <Col lg={7}>
            <Card className="kim-card p-3 h-100">
              <div className="d-flex align-items-center gap-2 mb-3">
                <Receipt size={17} style={{ color: 'var(--kim-emerald-800)' }} />
                <h6 className="fw-bold mb-0">Normalized Sales Records</h6>
              </div>
              <DataTable
                columns={[
                  { key: 'sale_date', label: 'Date', className: 'tabular-nums' },
                  { key: 'dish_name', label: 'Dish', render: (s) => <span className="fw-medium">{s.dish_name}</span> },
                  { key: 'quantity_sold', label: 'Qty', className: 'tabular-nums' },
                  { key: 'source_type', label: 'Source', render: (s) => <StatusBadge status="OPEN" label={s.source_type} /> },
                ]}
                data={sales}
                searchKeys={['dish_name', 'source_type']}
                searchPlaceholder="Filter sales by dish..."
                pageSize={8}
                emptyTitle="No sales records yet"
              />
            </Card>
          </Col>
        </Row>
      )}
    </div>
  )
}
