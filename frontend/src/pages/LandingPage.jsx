import { Badge, Button, Card, Col, Container, Navbar, Row } from 'react-bootstrap'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BarChart3,
  CheckCircle2,
  ChefHat,
  Clock,
  ShieldCheck,
  Store,
  Truck,
} from 'lucide-react'
import { KimBrandMark, KitchenHeroIllustration } from '../components/ui/KitchenGraphics'

export function LandingPage() {
  const features = [
    {
      icon: Clock,
      title: 'FEFO & Batch Expiry Control',
      desc: 'Automatically prioritize earliest-expiring usable stock and prevent expired ingredients from reaching prep.',
    },
    {
      icon: BarChart3,
      title: 'Honest Demand Forecasting',
      desc: 'Starts with statistical baselines and unlocks Scikit-learn models only when real sales history supports them.',
    },
    {
      icon: ChefHat,
      title: 'Expiry Promotion Intelligence',
      desc: 'Matches expiring ingredients to popular dishes with margin checks and manager approval workflows.',
    },
    {
      icon: Truck,
      title: 'Vendor & PO Automation',
      desc: 'Compare vendors by price, lead time, MOQ, and delivery reliability with verified goods receipt.',
    },
  ]

  return (
    <div className="min-vh-100 d-flex flex-column" style={{ backgroundColor: 'var(--kim-slate-50)' }}>
      <Navbar bg="white" className="border-bottom px-3 px-md-4 py-3">
        <Navbar.Brand className="fw-bold fs-5 d-flex align-items-center gap-2 text-dark">
          <KimBrandMark size={30} />
          <span>KIM</span>
          <Badge bg="light" text="dark" className="border fw-normal">Kitchen SaaS</Badge>
        </Navbar.Brand>
        <div className="ms-auto d-flex gap-2">
          <Button as={Link} to="/login" variant="outline-secondary" size="sm">
            Sign In
          </Button>
          <Button as={Link} to="/register" variant="primary" size="sm">
            Register Business
          </Button>
        </div>
      </Navbar>

      <Container className="py-5 flex-grow-1">
        <Row className="align-items-center g-4 mb-5">
          <Col lg={6}>
            <Badge bg="success" className="mb-3 px-3 py-2 fw-medium">
              Multi-Tenant Kitchen Intelligence
            </Badge>
            <h1 className="display-5 fw-bold text-dark mb-3" style={{ letterSpacing: '-0.03em' }}>
              Smart kitchen inventory from a single pushcart to a multi-branch chain.
            </h1>
            <p className="lead text-secondary mb-4">
              Manage batch-level stock with FEFO, forecast dish and ingredient demand from real POS sales,
              prevent expiry wastage with manager-approved promotions, and streamline vendor procurement.
            </p>
            <div className="d-flex gap-3 flex-wrap mb-4">
              <Button as={Link} to="/register" size="lg" variant="primary" className="d-inline-flex align-items-center gap-2">
                <span>Start Free Workspace</span>
                <ArrowRight size={18} />
              </Button>
              <Button as={Link} to="/accept-invite" size="lg" variant="outline-secondary">
                Accept Team Invitation
              </Button>
            </div>
            <div className="d-flex flex-wrap gap-3 small text-secondary">
              <span className="d-inline-flex align-items-center gap-1">
                <CheckCircle2 size={15} style={{ color: 'var(--kim-emerald-700)' }} /> Single Restaurant &amp; Pushcarts
              </span>
              <span className="d-inline-flex align-items-center gap-1">
                <CheckCircle2 size={15} style={{ color: 'var(--kim-emerald-700)' }} /> Multi-Branch Chains
              </span>
              <span className="d-inline-flex align-items-center gap-1">
                <CheckCircle2 size={15} style={{ color: 'var(--kim-emerald-700)' }} /> Dynamic RBAC
              </span>
            </div>
          </Col>
          <Col lg={6}>
            <Card className="kim-card p-3 bg-white">
              <KitchenHeroIllustration className="rounded-3 mb-3" />
              <div className="d-flex align-items-center gap-2 px-1">
                <Store size={18} style={{ color: 'var(--kim-emerald-800)' }} />
                <span className="small fw-semibold text-dark">
                  One adaptable platform for pushcarts, food trucks, independent restaurants, and chains.
                </span>
              </div>
            </Card>
          </Col>
        </Row>

        <Row className="g-3">
          {features.map((f) => {
            const Icon = f.icon
            return (
              <Col md={6} lg={3} key={f.title}>
                <Card className="h-100 kim-stat-card p-3">
                  <Card.Body className="p-1">
                    <div className="kim-icon-box kim-icon-emerald mb-3">
                      <Icon size={18} />
                    </div>
                    <Card.Title className="fs-6 fw-bold text-dark">{f.title}</Card.Title>
                    <Card.Text className="text-secondary small mb-0">{f.desc}</Card.Text>
                  </Card.Body>
                </Card>
              </Col>
            )
          })}
        </Row>
      </Container>

      <footer className="border-top bg-white py-3 px-4 text-muted small d-flex justify-content-between align-items-center flex-wrap gap-2">
        <span>KIM — Kitchen Inventory Management Platform</span>
        <span className="d-inline-flex align-items-center gap-1">
          <ShieldCheck size={14} /> Tenant-Isolated RS256 Auth &amp; RBAC
        </span>
      </footer>
    </div>
  )
}
