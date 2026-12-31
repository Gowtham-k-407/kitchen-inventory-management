import { useCallback, useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Form, Row, Table } from 'react-bootstrap'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'

export function RecipesPage() {
  const { hasPermission } = useAuth()
  const [dishes, setDishes] = useState([])
  const [ingredients, setIngredients] = useState([])
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [calcDishId, setCalcDishId] = useState('')
  const [servings, setServings] = useState(50)
  const [calcResult, setCalcResult] = useState([])

  const [newDish, setNewDish] = useState({ name: '', dish_category: 'MAIN_COURSE', selling_price: '', ingredient_id: '', qty: '0.2', unit: 'kg' })

  const loadData = useCallback(async () => {
    try {
      const [dishData, ingData] = await Promise.all([
        apiRequest('/api/v1/dishes'),
        apiRequest('/api/v1/ingredients').catch(() => []),
      ])
      setDishes(dishData)
      setIngredients(ingData)
      if (dishData.length > 0 && !calcDishId) setCalcDishId(dishData[0].id)
      if (ingData.length > 0 && !newDish.ingredient_id) {
        setNewDish((d) => ({ ...d, ingredient_id: ingData[0].id, unit: ingData[0].default_unit }))
      }
    } catch (err) {
      setError(err.message)
    }
  }, [calcDishId, newDish.ingredient_id])

  useEffect(() => {
    loadData()
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const handleSeedStarter = async () => {
    setError('')
    try {
      await apiRequest('/api/v1/dishes/seed-starter-catalogue', { method: 'POST', body: {} })
      setSuccess('Starter sample dish catalogue loaded (marked as starter samples).')
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCreateDish = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const ing = ingredients.find((i) => i.id === newDish.ingredient_id)
      await apiRequest('/api/v1/dishes', {
        method: 'POST',
        body: {
          name: newDish.name,
          dish_category: newDish.dish_category,
          selling_price: newDish.selling_price ? Number(newDish.selling_price) : null,
          ingredients: ing
            ? [
                {
                  ingredient_id: ing.id,
                  ingredient_name: ing.name,
                  quantity_per_serving: Number(newDish.qty),
                  unit: newDish.unit,
                },
              ]
            : [],
        },
      })
      setNewDish((d) => ({ ...d, name: '', selling_price: '' }))
      setSuccess('Custom dish and recipe v1 created.')
      await loadData()
    } catch (err) {
      setError(err.message)
    }
  }

  const handleCalculate = async (e) => {
    e.preventDefault()
    if (!calcDishId) return
    setError('')
    try {
      const res = await apiRequest('/api/v1/recipes/calculate-requirements', {
        method: 'POST',
        body: { dishes: [{ dish_id: calcDishId, servings: Number(servings) }] },
      })
      setCalcResult(res)
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-3 flex-wrap gap-2">
        <h3 className="fw-bold mb-0">Dish Catalogue & Recipes</h3>
        {hasPermission('recipe.create') && (
          <Button variant="outline-primary" size="sm" onClick={handleSeedStarter}>
            Load Starter Sample Dishes
          </Button>
        )}
      </div>

      {error && <Alert variant="danger">{error}</Alert>}
      {success && <Alert variant="success">{success}</Alert>}

      <Row className="g-3 mb-4">
        <Col lg={6}>
          <Card className="kim-stat-card p-3 bg-white h-100">
            <h6 className="fw-bold">Ingredient Requirement Calculator</h6>
            <Form onSubmit={handleCalculate} className="d-flex gap-2 align-items-end flex-wrap mb-3">
              <Form.Group className="flex-grow-1">
                <Form.Label className="small">Dish</Form.Label>
                <Form.Select value={calcDishId} onChange={(e) => setCalcDishId(e.target.value)}>
                  {dishes.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </Form.Select>
              </Form.Group>
              <Form.Group style={{ width: 110 }}>
                <Form.Label className="small">Servings</Form.Label>
                <Form.Control type="number" min={1} value={servings} onChange={(e) => setServings(e.target.value)} />
              </Form.Group>
              <Button type="submit" size="sm">Calculate</Button>
            </Form>
            {calcResult.length > 0 && (
              <Table size="sm" className="mb-0">
                <thead><tr><th>Ingredient</th><th>Total Needed</th></tr></thead>
                <tbody>
                  {calcResult.map((r) => (
                    <tr key={r.ingredient_id}><td>{r.ingredient_name}</td><td>{r.required_quantity} {r.unit}</td></tr>
                  ))}
                </tbody>
              </Table>
            )}
          </Card>
        </Col>

        {hasPermission('recipe.create') && (
          <Col lg={6}>
            <Card className="kim-stat-card p-3 bg-white h-100">
              <h6 className="fw-bold">Create Custom Dish</h6>
              <Form onSubmit={handleCreateDish}>
                <Row className="g-2">
                  <Col md={6}>
                    <Form.Control required placeholder="Dish Name" value={newDish.name} onChange={(e) => setNewDish({ ...newDish, name: e.target.value })} />
                  </Col>
                  <Col md={6}>
                    <Form.Control type="number" step="0.01" placeholder="Selling Price" value={newDish.selling_price} onChange={(e) => setNewDish({ ...newDish, selling_price: e.target.value })} />
                  </Col>
                  <Col md={5}>
                    <Form.Select value={newDish.ingredient_id} onChange={(e) => setNewDish({ ...newDish, ingredient_id: e.target.value })}>
                      <option value="">Select Primary Ingredient</option>
                      {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
                    </Form.Select>
                  </Col>
                  <Col md={4}>
                    <Form.Control type="number" step="0.01" placeholder="Qty/serving" value={newDish.qty} onChange={(e) => setNewDish({ ...newDish, qty: e.target.value })} />
                  </Col>
                  <Col md={3}>
                    <Form.Select value={newDish.unit} onChange={(e) => setNewDish({ ...newDish, unit: e.target.value })}>
                      <option value="kg">kg</option><option value="g">g</option><option value="l">l</option><option value="ml">ml</option><option value="pcs">pcs</option>
                    </Form.Select>
                  </Col>
                </Row>
                <Button type="submit" size="sm" className="mt-3">Save Dish & Recipe</Button>
              </Form>
            </Card>
          </Col>
        )}
      </Row>

      <Card className="kim-stat-card p-3 bg-white">
        <Table responsive size="sm">
          <thead>
            <tr><th>Dish</th><th>Cuisine / Category</th><th>Price</th><th>Active Recipe</th><th>Ingredients per Serving</th></tr>
          </thead>
          <tbody>
            {dishes.map((d) => (
              <tr key={d.id}>
                <td className="fw-semibold">
                  {d.name} {d.is_starter_sample && <Badge bg="info-subtle" text="info">Starter Sample</Badge>}
                </td>
                <td>{d.cuisine_name || 'Custom'} / {d.dish_category}</td>
                <td>{d.selling_price ?? '—'}</td>
                <td>v{d.active_recipe?.version || '—'}</td>
                <td className="small">
                  {d.active_recipe?.ingredients.map((ri) => `${ri.ingredient_name}: ${ri.quantity_per_serving} ${ri.unit}`).join(', ') || 'No recipe'}
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Card>
    </div>
  )
}
