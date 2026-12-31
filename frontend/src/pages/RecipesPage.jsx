import { useCallback, useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Col, Form, Row, Table } from 'react-bootstrap'
import { Calculator, ChefHat, Sparkles } from 'lucide-react'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { DataTable } from '../components/ui/DataTable'
import { PageHeader } from '../components/ui/Primitives'
import { useToast } from '../components/ui/ToastProvider'

export function RecipesPage() {
  const { hasPermission } = useAuth()
  const { addToast } = useToast()
  const [dishes, setDishes] = useState([])
  const [ingredients, setIngredients] = useState([])
  const [error, setError] = useState('')
  const [calcDishId, setCalcDishId] = useState('')
  const [servings, setServings] = useState(50)
  const [calcResult, setCalcResult] = useState([])

  const [newDish, setNewDish] = useState({
    name: '',
    dish_category: 'MAIN_COURSE',
    selling_price: '',
    ingredient_id: '',
    qty: '0.2',
    unit: 'kg',
  })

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
      addToast('Starter sample dish catalogue loaded.')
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
      addToast('Custom dish and recipe v1 created.')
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

  const dishColumns = [
    {
      key: 'name',
      label: 'Dish',
      render: (d) => (
        <span className="fw-semibold text-dark">
          {d.name}{' '}
          {d.is_starter_sample && (
            <Badge bg="light" text="dark" className="border ms-1 fw-normal">
              Starter Sample
            </Badge>
          )}
        </span>
      ),
    },
    { key: 'dish_category', label: 'Cuisine / Category', render: (d) => `${d.cuisine_name || 'Custom'} • ${d.dish_category}` },
    { key: 'selling_price', label: 'Price', className: 'tabular-nums', render: (d) => (d.selling_price ? `$${d.selling_price}` : '—') },
    { key: 'version', label: 'Recipe', render: (d) => <Badge bg="secondary">v{d.active_recipe?.version || '—'}</Badge> },
    {
      key: 'ingredients',
      label: 'Ingredients per Serving',
      render: (d) => (
        <span className="small text-secondary">
          {d.active_recipe?.ingredients.map((ri) => `${ri.ingredient_name}: ${ri.quantity_per_serving} ${ri.unit}`).join(', ') || 'No recipe'}
        </span>
      ),
    },
  ]

  return (
    <div>
      <PageHeader
        title="Dish Catalogue & Recipes"
        subtitle="Manage restaurant-specific recipes, starter dishes, and ingredient prep math."
        actions={
          hasPermission('recipe.create') && (
            <Button variant="outline-primary" size="sm" className="d-inline-flex align-items-center gap-1" onClick={handleSeedStarter}>
              <Sparkles size={15} /> Load Starter Sample Dishes
            </Button>
          )
        }
      />

      {error && <Alert variant="danger">{error}</Alert>}

      <Row className="g-3 mb-4">
        <Col lg={6}>
          <Card className="kim-card p-3 h-100">
            <div className="d-flex align-items-center gap-2 mb-3">
              <Calculator size={17} style={{ color: 'var(--kim-emerald-800)' }} />
              <h6 className="fw-bold mb-0">Ingredient Requirement Calculator</h6>
            </div>
            <Form onSubmit={handleCalculate} className="d-flex gap-2 align-items-end flex-wrap mb-3">
              <Form.Group className="flex-grow-1">
                <Form.Label className="small fw-medium">Dish</Form.Label>
                <Form.Select value={calcDishId} onChange={(e) => setCalcDishId(e.target.value)}>
                  {dishes.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </Form.Select>
              </Form.Group>
              <Form.Group style={{ width: 110 }}>
                <Form.Label className="small fw-medium">Servings</Form.Label>
                <Form.Control type="number" min={1} value={servings} onChange={(e) => setServings(e.target.value)} />
              </Form.Group>
              <Button type="submit" size="sm">Calculate</Button>
            </Form>
            {calcResult.length > 0 && (
              <Table size="sm" className="kim-table mb-0">
                <thead><tr><th>Ingredient</th><th>Total Needed</th></tr></thead>
                <tbody>
                  {calcResult.map((r) => (
                    <tr key={r.ingredient_id}><td>{r.ingredient_name}</td><td className="tabular-nums fw-semibold">{r.required_quantity} {r.unit}</td></tr>
                  ))}
                </tbody>
              </Table>
            )}
          </Card>
        </Col>

        {hasPermission('recipe.create') && (
          <Col lg={6}>
            <Card className="kim-card p-3 h-100">
              <div className="d-flex align-items-center gap-2 mb-3">
                <ChefHat size={17} style={{ color: 'var(--kim-emerald-800)' }} />
                <h6 className="fw-bold mb-0">Create Custom Dish</h6>
              </div>
              <Form onSubmit={handleCreateDish}>
                <Row className="g-2">
                  <Col md={6}><Form.Control required placeholder="Dish Name" value={newDish.name} onChange={(e) => setNewDish({ ...newDish, name: e.target.value })} /></Col>
                  <Col md={6}><Form.Control type="number" step="0.01" placeholder="Selling Price" value={newDish.selling_price} onChange={(e) => setNewDish({ ...newDish, selling_price: e.target.value })} /></Col>
                  <Col md={5}>
                    <Form.Select value={newDish.ingredient_id} onChange={(e) => setNewDish({ ...newDish, ingredient_id: e.target.value })}>
                      <option value="">Primary Ingredient</option>
                      {ingredients.map((i) => <option key={i.id} value={i.id}>{i.name}</option>)}
                    </Form.Select>
                  </Col>
                  <Col md={4}><Form.Control type="number" step="0.01" placeholder="Qty/serving" value={newDish.qty} onChange={(e) => setNewDish({ ...newDish, qty: e.target.value })} /></Col>
                  <Col md={3}><Form.Select value={newDish.unit} onChange={(e) => setNewDish({ ...newDish, unit: e.target.value })}><option value="kg">kg</option><option value="g">g</option><option value="l">l</option><option value="ml">ml</option><option value="pcs">pcs</option></Form.Select></Col>
                </Row>
                <Button type="submit" size="sm" className="mt-3">Save Dish &amp; Recipe</Button>
              </Form>
            </Card>
          </Col>
        )}
      </Row>

      <Card className="kim-card p-3">
        <DataTable
          columns={dishColumns}
          data={dishes}
          searchKeys={['name', 'dish_category']}
          searchPlaceholder="Search dishes..."
          emptyTitle="No dishes in catalogue"
          emptyDescription="Load the starter sample dishes or create your first custom dish above."
        />
      </Card>
    </div>
  )
}
