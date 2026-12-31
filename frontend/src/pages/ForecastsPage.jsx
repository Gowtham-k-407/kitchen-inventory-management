import { useCallback, useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Form, Row, Table } from 'react-bootstrap'
import { BarChart3, Play } from 'lucide-react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { DataTable } from '../components/ui/DataTable'
import { EmptyState, LoadingSkeleton, PageHeader, StatusBadge } from '../components/ui/Primitives'
import { useToast } from '../components/ui/ToastProvider'

export function ForecastsPage() {
  const { activeLocation, hasPermission } = useAuth()
  const { addToast } = useToast()
  const [runs, setRuns] = useState([])
  const [horizonDays, setHorizonDays] = useState(7)
  const [loading, setLoading] = useState(true)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')

  const loadRuns = useCallback(async () => {
    setLoading(true)
    try {
      const data = await apiRequest('/api/v1/forecasts/runs')
      setRuns(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [activeLocation]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    loadRuns()
  }, [loadRuns])

  const handleRunForecast = async () => {
    setError('')
    setRunning(true)
    try {
      await apiRequest('/api/v1/forecasts/run', {
        method: 'POST',
        body: { horizon_days: Number(horizonDays), holiday_dates: [] },
      })
      addToast(`Demand forecast generated for ${horizonDays}-day horizon.`)
      await loadRuns()
    } catch (err) {
      setError(err.message)
    } finally {
      setRunning(false)
    }
  }

  const latest = runs[0] || null
  const dishResults = latest ? latest.results.filter((r) => r.target_type === 'DISH') : []
  const chartRows = Object.values(
    dishResults.reduce((acc, row) => {
      if (!acc[row.forecast_date]) acc[row.forecast_date] = { date: row.forecast_date }
      acc[row.forecast_date][row.target_name] = Number(row.predicted_quantity)
      return acc
    }, {}),
  )
  const dishNames = [...new Set(dishResults.map((r) => r.target_name))]
  const colors = ['#065f46', '#0284c7', '#d97706', '#6d28d9', '#dc2626']

  return (
    <div>
      <PageHeader
        title="Demand Forecasting & Replenishment"
        subtitle="Statistical baselines and Scikit-learn ML models driven by normalized POS sales."
        badge={activeLocation?.location_name}
        actions={
          hasPermission('forecast.run') && (
            <div className="d-flex gap-2 align-items-center">
              <Form.Select
                size="sm"
                style={{ width: 135 }}
                value={horizonDays}
                onChange={(e) => setHorizonDays(e.target.value)}
              >
                <option value={7}>7-Day Horizon</option>
                <option value={14}>14-Day Horizon</option>
                <option value={30}>30-Day Horizon</option>
              </Form.Select>
              <Button size="sm" onClick={handleRunForecast} disabled={running} className="d-inline-flex align-items-center gap-1">
                <Play size={14} /> {running ? 'Running...' : 'Run Forecast'}
              </Button>
            </div>
          )
        }
      />

      {error && <Alert variant="danger">{error}</Alert>}

      {loading ? (
        <LoadingSkeleton />
      ) : !latest ? (
        <Card className="kim-card p-4">
          <EmptyState
            icon={BarChart3}
            title="No forecast runs yet"
            description="Import CSV sales or enter manual sales first, then click Run Forecast to analyze demand and shortages."
          />
        </Card>
      ) : (
        <>
          <Alert variant={latest.data_sufficiency === 'DATA_SUFFICIENT' ? 'success' : 'warning'} className="d-flex align-items-center gap-2 flex-wrap">
            <StatusBadge status={latest.data_sufficiency} />
            <span className="small">
              <strong>{latest.history_days_count} historical day(s)</strong> — {latest.notes}
            </span>
          </Alert>

          <Row className="g-3 mb-4">
            <Col lg={7}>
              <Card className="kim-card p-3 h-100">
                <h6 className="fw-bold mb-3">Predicted Dish Demand</h6>
                {chartRows.length === 0 ? (
                  <EmptyState title="Insufficient history to plot predictions" />
                ) : (
                  <div style={{ width: '100%', height: 270 }}>
                    <ResponsiveContainer>
                      <LineChart data={chartRows}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#475569' }} />
                        <YAxis tick={{ fontSize: 11, fill: '#475569' }} />
                        <Tooltip />
                        <Legend />
                        {dishNames.slice(0, 5).map((name, i) => (
                          <Line key={name} type="monotone" dataKey={name} stroke={colors[i % colors.length]} strokeWidth={2} dot={{ r: 3 }} />
                        ))}
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </Card>
            </Col>

            <Col lg={5}>
              <Card className="kim-card p-3 h-100">
                <h6 className="fw-bold mb-3">Model Evaluation Metrics</h6>
                {latest.metrics.length === 0 ? (
                  <EmptyState title="Evaluation metrics unavailable" description="At least 7 days of historical sales are required for holdout validation." />
                ) : (
                  <Table size="sm" responsive className="kim-table mb-0">
                    <thead><tr><th>Dish</th><th>Model</th><th>MAE</th><th>RMSE</th><th>WAPE%</th></tr></thead>
                    <tbody>
                      {latest.metrics.map((m) => (
                        <tr key={m.id}>
                          <td className="fw-medium">{m.dish_name}</td>
                          <td>{m.model_name} {m.is_selected && <Badge bg="success" className="ms-1">Selected</Badge>}</td>
                          <td className="tabular-nums">{m.mae}</td>
                          <td className="tabular-nums">{m.rmse}</td>
                          <td className="tabular-nums">{m.wape ?? '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </Table>
                )}
              </Card>
            </Col>
          </Row>

          <Card className="kim-card p-3">
            <h6 className="fw-bold mb-3">Ingredient Shortage &amp; Replenishment Recommendations</h6>
            <DataTable
              columns={[
                { key: 'ingredient_name', label: 'Ingredient', render: (r) => <span className="fw-semibold">{r.ingredient_name}</span> },
                { key: 'current_usable_stock', label: 'Usable Stock', className: 'tabular-nums', render: (r) => `${r.current_usable_stock} ${r.unit}` },
                { key: 'predicted_demand', label: 'Predicted Demand', className: 'tabular-nums', render: (r) => `${r.predicted_demand} ${r.unit}` },
                {
                  key: 'shortage_quantity',
                  label: 'Shortage',
                  className: 'tabular-nums',
                  render: (r) => (
                    <span className={Number(r.shortage_quantity) > 0 ? 'text-danger fw-bold' : 'text-muted'}>
                      {r.shortage_quantity} {r.unit}
                    </span>
                  ),
                },
                {
                  key: 'recommended_order_quantity',
                  label: 'Recommended Order',
                  className: 'tabular-nums fw-bold',
                  render: (r) => <span style={{ color: 'var(--kim-emerald-800)' }}>{r.recommended_order_quantity} {r.unit}</span>,
                },
                { key: 'confidence_label', label: 'Confidence', render: (r) => <StatusBadge status={r.confidence_label} /> },
              ]}
              data={latest.replenishments}
              searchKeys={['ingredient_name']}
              searchPlaceholder="Filter replenishment items..."
              emptyTitle="No ingredient shortages detected"
            />
          </Card>
        </>
      )}
    </div>
  )
}
