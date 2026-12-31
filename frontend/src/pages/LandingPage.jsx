import { Badge, Button, Card, Col, Container, Navbar, Row } from 'react-bootstrap'
import { Link } from 'react-router-dom'

export function LandingPage() {
  return (
    <div className="min-vh-100 d-flex flex-column bg-light">
      <Navbar bg="white" className="border-bottom px-4 py-3">
        <Navbar.Brand className="fw-bold fs-4 text-primary">
          KIM <Badge bg="primary-subtle" text="primary" className="fw-normal fs-6">Kitchen Inventory</Badge>
        </Navbar.Brand>
        <div className="ms-auto d-flex gap-2">
          <Button as={Link} to="/login" variant="outline-primary">
            Sign In
          </Button>
          <Button as={Link} to="/register" variant="primary">
            Register Business
          </Button>
        </div>
      </Navbar>

      <Container className="py-5 flex-grow-1">
        <Row className="align-items-center g-4 mb-5">
          <Col lg={7}>
            <Badge bg="success-subtle" text="success" className="mb-2">
              Multi-Tenant SaaS Inventory Intelligence
            </Badge>
            <h1 className="display-5 fw-bold text-dark mb-3">
              Smart kitchen inventory from a single pushcart to a multi-branch chain.
            </h1>
            <p className="lead text-secondary mb-4">
              Manage batch-level stock with FEFO, forecast dish and ingredient demand from real sales,
              prevent expiry wastage with manager-approved promotions, and streamline vendor procurement—all
              on one isolated, role-aware platform.
            </p>
            <div className="d-flex gap-3 flex-wrap">
              <Button as={Link} to="/register" size="lg" variant="primary">
                Get Started Free
              </Button>
              <Button as={Link} to="/accept-invite" size="lg" variant="outline-secondary">
                Accept Team Invitation
              </Button>
            </div>
          </Col>
          <Col lg={5}>
            <Card className="kim-stat-card p-4 bg-white">
              <h5 className="fw-bold mb-3">Built for every food business</h5>
              <ul className="list-unstyled mb-0 d-grid gap-2 text-secondary">
                <li><strong>Single Restaurant:</strong> Ready out of the box with zero branch setup friction.</li>
                <li><strong>Multi-Branch Chain:</strong> Consolidated owner view plus branch transfers & approvals.</li>
                <li><strong>Pushcart & Food Stall:</strong> Simplified quick stock, expiry alerts, and sales entry.</li>
                <li><strong>Dynamic RBAC:</strong> Scope-aware permissions for Owners, Managers, Cooks, and custom roles.</li>
              </ul>
            </Card>
          </Col>
        </Row>

        <Row className="g-3">
          {[
            ['FEFO & Batch Tracking', 'Prioritize earliest-expiring usable stock and block expired batches automatically.'],
            ['Honest ML Forecasting', 'Starts with statistical baselines and unlocks Scikit-learn models when sales history supports it.'],
            ['Expiry Promotion Engine', 'Matches expiring ingredients to popular dishes with margin checks and manager approval.'],
            ['Vendor & Procurement', 'Compare vendors by price, MOQ, lead time, and reliability with verified goods receipt.'],
          ].map(([title, desc]) => (
            <Col md={6} lg={3} key={title}>
              <Card className="h-100 kim-stat-card p-3 bg-white">
                <Card.Body>
                  <Card.Title className="fs-6 fw-bold">{title}</Card.Title>
                  <Card.Text className="text-secondary small mb-0">{desc}</Card.Text>
                </Card.Body>
              </Card>
            </Col>
          ))}
        </Row>
      </Container>
    </div>
  )
}
