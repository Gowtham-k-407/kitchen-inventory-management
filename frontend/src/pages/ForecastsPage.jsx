import { useCallback, useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Form, Row, Spinner, Table } from 'react-bootstrap'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'

export function ForecastsPage() {
  const { activeLocation, hasPermission } = useAuth()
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
  const colors = ['#0d6efd', '#198754', '#fd7e14', '#6f42c1', '#dc3545']

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
        <h3 className="fw-bold mb-0">Demand Forecasting & Replenishment</h3>
        {hasPermission('forecast.run') && (
          <div className="d-flex gap-2 align-items-center">
            <Form.Select
              size="sm"
              style={{ width: 130 }}
              value={horizonDays}
              onChange={(e) => setHorizonDays(e.target.value)}
            >
              <option value={7}>7-Day Horizon</option>
              <option value={14}>14-Day Horizon</option>
              <option value={30}>30-Day Horizon</option>
            </Form.Select>
            <Button size="sm" onClick={handleRunForecast} disabled={running}>
              {running ? 'Running...' : 'Run Demand Forecast'}
            </Button>
          </div>
        )}
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {loading ? (
        <Spinner animation="border" />
      ) : !latest ? (
        <Card className="kim-stat-card p-4 bg-white text-muted">
          No forecast runs yet. Import or enter historical sales first, then click "Run Demand Forecast".
        </Card>
      ) : (
        <>
          <Alert variant={latest.data_sufficiency === 'DATA_SUFFICIENT' ? 'success' : 'warning'}>
            <strong>Data Basis:</strong>{' '}
            <Badge bg="dark">{latest.data_sufficiency}</Badge> ({latest.history_days_count} historical days) — {latest.notes}
          </Alert>

          <Row className="g-3 mb-4">
            <Col lg={7}>
              <Card className="kim-stat-card p-3 bg-white h-100">
                <h6 className="fw-bold mb-3">Predicted Dish Demand</h6>
                {chartRows.length === 0 ? (
                  <div className="text-muted small py-4 text-center">Insufficient sales history to plot predictions.</div>
                ) : (
                  <div style={{ width: '100%', height: 260 }}>
                    <ResponsiveContainer>
                      <LineChart data={chartRows}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                        <YAxis />
                        <Tooltip />
                        <Legend />
                        {dishNames.slice(0, 5).map((name, i) => (
                          <Line key={name} type="monotone" dataKey={name} stroke={colors[i % colors.length]} strokeWidth={2} />
                        ))}
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </Card>
            </Col>
            <Col lg={5}>
              <Card className="kim-stat-card p-3 bg-white h-100">
                <h6 className="fw-bold mb-3">Model Evaluation Metrics</h6>
                {latest.metrics.length === 0 ? (
                  <div className="text-muted small">Metrics require at least 7 days of sales history.</div>
                ) : (
                  <Table size="sm" responsive>
                    <thead><tr><th>Dish</th><th>Model</th><th>MAE</th><th>RMSE</th><th>WAPE%</th></tr></thead>
                    <tbody>
                      {latest.metrics.map((m) => (
                        <tr key={m.id}>
                          <td>{m.dish_name}</td>
                          <td>{m.model_name} {m.is_selected && <Badge bg="primary">Selected</Badge>}</td>
                          <td>{m.mae}</td>
                          <td>{m.rmse}</td>
                          <td>{m.wape ?? '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </Table>
                )}
              </Card>
            </Col>
          </Row>

          <Card className="kim-stat-card p-3 bg-white">
            <h6 className="fw-bold mb-3">Ingredient Shortage & Replenishment Recommendations</h6>
            <Table size="sm" responsive className="mb-0">
              <thead>
                <tr><th>Ingredient</th><th>Usable Stock</th><th>Predicted Demand</th><th>Shortage</th><th>Recommended Order</th><th>Confidence</th></tr>
              </thead>
              <tbody>
                {latest.replenishments.map((r) => (
                  <tr key={r.id}>
                    <td className="fw-semibold">{r.ingredient_name}</td>
                    <td>{r.current_usable_stock} {r.unit}</td>
                    <td>{r.predicted_demand} {r.unit}</td>
                    <td className={Number(r.shortage_quantity) > 0 ? 'text-danger fw-bold' : ''}>{r.shortage_quantity} {r.unit}</td>
                    <td className="fw-bold text-primary">{r.recommended_order_quantity} {r.unit}</td>
                    <td><Badge bg="secondary">{r.confidence_label}</Badge></td>
                  </tr>
                ))}
              </tbody>
            </Table>
          </Card>
        </>
      )}
    </div>
  )
}
