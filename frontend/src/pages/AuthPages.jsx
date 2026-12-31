import { useState } from 'react'
import { Alert, Button, Card, Col, Container, Form, InputGroup, Row, Spinner } from 'react-bootstrap'
import { Link, useNavigate } from 'react-router-dom'
import { Eye, EyeOff, KeyRound, Lock, Mail, ShieldCheck, Store, UserPlus } from 'lucide-react'
import { apiRequest } from '../api/client'
import { useAuth } from '../context/AuthContext'

function AuthSplitShell({ title, subtitle, children }) {
  return (
    <div className="min-vh-100 d-flex align-items-center py-4" style={{ backgroundColor: 'var(--kim-slate-50)' }}>
      <Container>
        <Row className="justify-content-center">
          <Col lg={10} xl={9}>
            <Card className="kim-card overflow-hidden">
              <Row className="g-0">
                <Col md={5} className="kim-auth-brand p-4 p-lg-5 d-none d-md-flex flex-column justify-content-between">
                  <div>
                    <Link to="/" className="text-white text-decoration-none d-inline-flex align-items-center gap-2 fw-bold fs-5 mb-4">
                      <span className="d-inline-flex align-items-center justify-content-center rounded-2 bg-white text-dark fw-bold" style={{ width: 28, height: 28, fontSize: '0.85rem' }}>
                        K
                      </span>
                      KIM Platform
                    </Link>
                    <h4 className="fw-bold mb-3">Precision kitchen operations, zero guesswork.</h4>
                    <p className="small opacity-75 mb-0">
                      Real-time FEFO batch tracking, sales-driven ML demand forecasting, expiry-triggered promotions,
                      and verified vendor procurement.
                    </p>
                  </div>
                  <div className="small opacity-75 d-flex align-items-center gap-2 pt-4">
                    <ShieldCheck size={16} />
                    <span>Multi-tenant isolated &amp; scope-aware RBAC</span>
                  </div>
                </Col>
                <Col md={7} className="p-4 p-lg-5 bg-white">
                  <h3 className="fw-bold text-dark mb-1">{title}</h3>
                  <p className="text-muted small mb-4">{subtitle}</p>
                  {children}
                </Col>
              </Row>
            </Card>
          </Col>
        </Row>
      </Container>
    </div>
  )
}

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPw, setShowPw] = useState(false)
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
    <AuthSplitShell title="Sign in to KIM" subtitle="Enter your credentials to access your kitchen workspace">
      {error && <Alert variant="danger" className="small">{error}</Alert>}
      <Form onSubmit={handleSubmit}>
        <Form.Group className="mb-3">
          <Form.Label className="small fw-medium">Work Email</Form.Label>
          <InputGroup>
            <InputGroup.Text className="bg-white text-muted"><Mail size={15} /></InputGroup.Text>
            <Form.Control
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="chef@restaurant.com"
            />
          </InputGroup>
        </Form.Group>
        <Form.Group className="mb-3">
          <Form.Label className="small fw-medium">Password</Form.Label>
          <InputGroup>
            <InputGroup.Text className="bg-white text-muted"><Lock size={15} /></InputGroup.Text>
            <Form.Control
              type={showPw ? 'text' : 'password'}
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
            <Button variant="outline-secondary" onClick={() => setShowPw(!showPw)} aria-label="Toggle password visibility">
              {showPw ? <EyeOff size={15} /> : <Eye size={15} />}
            </Button>
          </InputGroup>
        </Form.Group>
        <Button type="submit" variant="primary" className="w-100 py-2" disabled={loading}>
          {loading ? <Spinner size="sm" animation="border" /> : 'Sign In'}
        </Button>
      </Form>
      <div className="d-flex justify-content-between mt-4 small">
        <Link to="/forgot-password" className="text-decoration-none">Forgot password?</Link>
        <Link to="/register" className="text-decoration-none fw-medium">Register a business</Link>
      </div>
    </AuthSplitShell>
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
    <AuthSplitShell
      title="Register your food business"
      subtitle="Works seamlessly for single outlets, pushcarts, food trucks, or multi-branch chains."
    >
      {error && <Alert variant="danger" className="small">{error}</Alert>}
      <Form onSubmit={handleSubmit}>
        <Row className="g-3">
          <Col sm={6}>
            <Form.Group>
              <Form.Label className="small fw-medium">Your Full Name</Form.Label>
              <Form.Control required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            </Form.Group>
          </Col>
          <Col sm={6}>
            <Form.Group>
              <Form.Label className="small fw-medium">Work Email</Form.Label>
              <Form.Control type="email" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </Form.Group>
          </Col>
          <Col sm={6}>
            <Form.Group>
              <Form.Label className="small fw-medium">Password (min 8 chars)</Form.Label>
              <Form.Control type="password" minLength={8} required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
            </Form.Group>
          </Col>
          <Col sm={6}>
            <Form.Group>
              <Form.Label className="small fw-medium">Business Name</Form.Label>
              <Form.Control required value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })} />
            </Form.Group>
          </Col>
          <Col sm={6}>
            <Form.Group>
              <Form.Label className="small fw-medium">Business Model</Form.Label>
              <Form.Select value={form.business_type} onChange={(e) => setForm({ ...form, business_type: e.target.value })}>
                <option value="SINGLE_RESTAURANT">Single Restaurant</option>
                <option value="CHAIN">Multi-Branch Restaurant Chain</option>
                <option value="CLOUD_KITCHEN">Cloud Kitchen</option>
                <option value="PUSHCART">Pushcart</option>
                <option value="FOOD_TRUCK">Food Truck</option>
                <option value="FOOD_STALL">Food Stall</option>
              </Form.Select>
            </Form.Group>
          </Col>
          <Col sm={6}>
            <Form.Group>
              <Form.Label className="small fw-medium">Primary Location (optional)</Form.Label>
              <Form.Control
                placeholder="e.g., Main Kitchen or Cart #1"
                value={form.initial_location_name}
                onChange={(e) => setForm({ ...form, initial_location_name: e.target.value })}
              />
            </Form.Group>
          </Col>
          <Col sm={6}>
            <Form.Group>
              <Form.Label className="small fw-medium">Phone</Form.Label>
              <Form.Control value={form.contact_phone} onChange={(e) => setForm({ ...form, contact_phone: e.target.value })} />
            </Form.Group>
          </Col>
          <Col sm={6}>
            <Form.Group>
              <Form.Label className="small fw-medium">Address</Form.Label>
              <Form.Control value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
            </Form.Group>
          </Col>
        </Row>
        <Button type="submit" variant="primary" className="w-100 py-2 mt-4 d-inline-flex align-items-center justify-content-center gap-2" disabled={loading}>
          <Store size={16} />
          <span>{loading ? 'Creating workspace...' : 'Create Business Account'}</span>
        </Button>
      </Form>
      <div className="mt-3 text-center small">
        Already registered? <Link to="/login" className="text-decoration-none fw-medium">Sign in</Link>
      </div>
    </AuthSplitShell>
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
    <AuthSplitShell title="Join Your Team" subtitle="Activate your invited kitchen or management account">
      {error && <Alert variant="danger" className="small">{error}</Alert>}
      <Form onSubmit={handleSubmit}>
        <Form.Group className="mb-3">
          <Form.Label className="small fw-medium">Invitation Token</Form.Label>
          <Form.Control required value={form.invitation_token} onChange={(e) => setForm({ ...form, invitation_token: e.target.value })} />
        </Form.Group>
        <Form.Group className="mb-3">
          <Form.Label className="small fw-medium">Full Name</Form.Label>
          <Form.Control required value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
        </Form.Group>
        <Form.Group className="mb-3">
          <Form.Label className="small fw-medium">Choose Password</Form.Label>
          <Form.Control type="password" minLength={8} required value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
        </Form.Group>
        <Button type="submit" className="w-100 py-2 d-inline-flex align-items-center justify-content-center gap-2" disabled={loading}>
          <UserPlus size={16} />
          <span>{loading ? 'Activating...' : 'Activate Account'}</span>
        </Button>
      </Form>
      <div className="mt-3 text-center small">
        <Link to="/login" className="text-decoration-none">Back to Sign In</Link>
      </div>
    </AuthSplitShell>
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
    <AuthSplitShell title="Password Recovery" subtitle="Request a reset token and set a new password">
      {statusMsg && <Alert variant="info" className="small">{statusMsg}</Alert>}
      {error && <Alert variant="danger" className="small">{error}</Alert>}
      <Form onSubmit={requestReset} className="mb-4 pb-3 border-bottom">
        <Form.Group className="mb-2">
          <Form.Label className="small fw-medium">Account Email</Form.Label>
          <Form.Control type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Form.Group>
        <Button type="submit" variant="outline-primary" size="sm" className="d-inline-flex align-items-center gap-1">
          <KeyRound size={14} /> Request Reset Token
        </Button>
      </Form>
      <Form onSubmit={confirmReset}>
        <Form.Group className="mb-2">
          <Form.Label className="small fw-medium">Reset Token</Form.Label>
          <Form.Control required value={resetToken} onChange={(e) => setResetToken(e.target.value)} />
        </Form.Group>
        <Form.Group className="mb-3">
          <Form.Label className="small fw-medium">New Password</Form.Label>
          <Form.Control type="password" minLength={8} required value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
        </Form.Group>
        <Button type="submit" variant="primary" className="w-100 py-2">Reset Password</Button>
      </Form>
      <div className="mt-3 text-center small">
        <Link to="/login" className="text-decoration-none">Back to Sign In</Link>
      </div>
    </AuthSplitShell>
  )
}
