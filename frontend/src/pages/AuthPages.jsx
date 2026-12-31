import { useState } from 'react'
import { Alert, Button, Card, Col, Container, Form, Row, Spinner } from 'react-bootstrap'
import { Link, useNavigate } from 'react-router-dom'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await login(email, password)
      navigate('/app')
    } catch (err) {
      setError(err.message || 'Login failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Container className="py-5">
      <Row className="justify-content-center">
        <Col md={6} lg={5}>
          <Card className="kim-stat-card p-4 bg-white">
            <h3 className="fw-bold mb-1">Sign in to KIM</h3>
            <p className="text-muted small mb-3">Access your kitchen inventory workspace</p>
            {error && <Alert variant="danger">{error}</Alert>}
            <Form onSubmit={handleSubmit}>
              <Form.Group className="mb-3">
                <Form.Label>Email</Form.Label>
                <Form.Control
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="chef@restaurant.com"
                />
              </Form.Group>
              <Form.Group className="mb-3">
                <Form.Label>Password</Form.Label>
                <Form.Control
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </Form.Group>
              <Button type="submit" variant="primary" className="w-100" disabled={loading}>
                {loading ? <Spinner size="sm" animation="border" /> : 'Sign In'}
              </Button>
            </Form>
            <div className="d-flex justify-content-between mt-3 small">
              <Link to="/forgot-password">Forgot password?</Link>
              <Link to="/register">Register a business</Link>
            </div>
          </Card>
        </Col>
      </Row>
    </Container>
  )
}

export function RegisterBusinessPage() {
  const { registerBusiness } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    business_name: '',
    business_type: 'SINGLE_RESTAURANT',
    contact_phone: '',
    address: '',
    initial_location_name: '',
  })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await registerBusiness({
        ...form,
        initial_location_name: form.initial_location_name || undefined,
      })
      navigate('/app')
    } catch (err) {
      setError(err.message || 'Registration failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Container className="py-5">
      <Row className="justify-content-center">
        <Col md={8} lg={6}>
          <Card className="kim-stat-card p-4 bg-white">
            <h3 className="fw-bold mb-1">Register your food business</h3>
            <p className="text-muted small mb-3">
              Works seamlessly for single outlets, pushcarts, food trucks, or multi-branch chains.
            </p>
            {error && <Alert variant="danger">{error}</Alert>}
            <Form onSubmit={handleSubmit}>
              <Row className="g-3">
                <Col md={6}>
                  <Form.Group>
                    <Form.Label>Your Full Name</Form.Label>
                    <Form.Control
                      required
                      value={form.full_name}
                      onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                    />
                  </Form.Group>
                </Col>
                <Col md={6}>
                  <Form.Group>
                    <Form.Label>Work Email</Form.Label>
                    <Form.Control
                      type="email"
                      required
                      value={form.email}
                      onChange={(e) => setForm({ ...form, email: e.target.value })}
                    />
                  </Form.Group>
                </Col>
                <Col md={6}>
                  <Form.Group>
                    <Form.Label>Password (min 8 chars)</Form.Label>
                    <Form.Control
                      type="password"
                      minLength={8}
                      required
                      value={form.password}
                      onChange={(e) => setForm({ ...form, password: e.target.value })}
                    />
                  </Form.Group>
                </Col>
                <Col md={6}>
                  <Form.Group>
                    <Form.Label>Business Name</Form.Label>
                    <Form.Control
                      required
                      value={form.business_name}
                      onChange={(e) => setForm({ ...form, business_name: e.target.value })}
                    />
                  </Form.Group>
                </Col>
                <Col md={6}>
                  <Form.Group>
                    <Form.Label>Business Model</Form.Label>
                    <Form.Select
                      value={form.business_type}
                      onChange={(e) => setForm({ ...form, business_type: e.target.value })}
                    >
                      <option value="SINGLE_RESTAURANT">Single Restaurant</option>
                      <option value="CHAIN">Multi-Branch Restaurant Chain</option>
                      <option value="CLOUD_KITCHEN">Cloud Kitchen</option>
                      <option value="PUSHCART">Pushcart</option>
                      <option value="FOOD_TRUCK">Food Truck</option>
                      <option value="FOOD_STALL">Food Stall</option>
                    </Form.Select>
                  </Form.Group>
                </Col>
                <Col md={6}>
                  <Form.Group>
                    <Form.Label>Primary Location Name (optional)</Form.Label>
                    <Form.Control
                      placeholder="e.g., Main Kitchen or Cart #1"
                      value={form.initial_location_name}
                      onChange={(e) => setForm({ ...form, initial_location_name: e.target.value })}
                    />
                  </Form.Group>
                </Col>
                <Col md={6}>
                  <Form.Group>
                    <Form.Label>Phone</Form.Label>
                    <Form.Control
                      value={form.contact_phone}
                      onChange={(e) => setForm({ ...form, contact_phone: e.target.value })}
                    />
                  </Form.Group>
                </Col>
                <Col md={6}>
                  <Form.Group>
                    <Form.Label>Address</Form.Label>
                    <Form.Control
                      value={form.address}
                      onChange={(e) => setForm({ ...form, address: e.target.value })}
                    />
                  </Form.Group>
                </Col>
              </Row>
              <Button type="submit" variant="primary" className="w-100 mt-4" disabled={loading}>
                {loading ? <Spinner size="sm" animation="border" /> : 'Create Business Account'}
              </Button>
            </Form>
            <div className="mt-3 text-center small">
              Already registered? <Link to="/login">Sign in</Link>
            </div>
          </Card>
        </Col>
      </Row>
    </Container>
  )
}

export function AcceptInvitePage() {
  const { registerInvited } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({ invitation_token: '', full_name: '', password: '' })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await registerInvited(form)
      navigate('/app')
    } catch (err) {
      setError(err.message || 'Unable to accept invitation')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Container className="py-5">
      <Row className="justify-content-center">
        <Col md={6} lg={5}>
          <Card className="kim-stat-card p-4 bg-white">
            <h3 className="fw-bold mb-2">Join Your Team</h3>
            {error && <Alert variant="danger">{error}</Alert>}
            <Form onSubmit={handleSubmit}>
              <Form.Group className="mb-3">
                <Form.Label>Invitation Token</Form.Label>
                <Form.Control
                  required
                  value={form.invitation_token}
                  onChange={(e) => setForm({ ...form, invitation_token: e.target.value })}
                />
              </Form.Group>
              <Form.Group className="mb-3">
                <Form.Label>Full Name</Form.Label>
                <Form.Control
                  required
                  value={form.full_name}
                  onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                />
              </Form.Group>
              <Form.Group className="mb-3">
                <Form.Label>Choose Password</Form.Label>
                <Form.Control
                  type="password"
                  minLength={8}
                  required
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                />
              </Form.Group>
              <Button type="submit" className="w-100" disabled={loading}>
                {loading ? 'Joining...' : 'Activate Account'}
              </Button>
            </Form>
            <div className="mt-3 text-center small">
              <Link to="/login">Back to Sign In</Link>
            </div>
          </Card>
        </Col>
      </Row>
    </Container>
  )
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [resetToken, setResetToken] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [statusMsg, setStatusMsg] = useState('')
  const [error, setError] = useState('')

  const requestReset = async (e) => {
    e.preventDefault()
    setError('')
    try {
      const res = await apiRequest('/api/v1/auth/password-reset/request', {
        method: 'POST',
        body: { email },
        skipAuth: true,
      })
      setStatusMsg(res.message + (res.dev_reset_token ? ` (Dev token: ${res.dev_reset_token})` : ''))
    } catch (err) {
      setError(err.message)
    }
  }

  const confirmReset = async (e) => {
    e.preventDefault()
    setError('')
    try {
      await apiRequest('/api/v1/auth/password-reset/confirm', {
        method: 'POST',
        body: { reset_token: resetToken, new_password: newPassword },
        skipAuth: true,
      })
      setStatusMsg('Password updated. You may now sign in.')
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <Container className="py-5">
      <Row className="justify-content-center">
        <Col md={6} lg={5}>
          <Card className="kim-stat-card p-4 bg-white">
            <h4 className="fw-bold mb-3">Password Recovery</h4>
            {statusMsg && <Alert variant="info">{statusMsg}</Alert>}
            {error && <Alert variant="danger">{error}</Alert>}
            <Form onSubmit={requestReset} className="mb-4">
              <Form.Group className="mb-2">
                <Form.Label>Account Email</Form.Label>
                <Form.Control type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
              </Form.Group>
              <Button type="submit" variant="outline-primary" size="sm">
                Request Reset Token
              </Button>
            </Form>
            <Form onSubmit={confirmReset}>
              <Form.Group className="mb-2">
                <Form.Label>Reset Token</Form.Label>
                <Form.Control required value={resetToken} onChange={(e) => setResetToken(e.target.value)} />
              </Form.Group>
              <Form.Group className="mb-3">
                <Form.Label>New Password</Form.Label>
                <Form.Control
                  type="password"
                  minLength={8}
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />
              </Form.Group>
              <Button type="submit" variant="primary" className="w-100">
                Reset Password
              </Button>
            </Form>
            <div className="mt-3 text-center small">
              <Link to="/login">Back to Sign In</Link>
            </div>
          </Card>
        </Col>
      </Row>
    </Container>
  )
}
