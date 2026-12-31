import { useMemo, useState } from 'react'
import { Button, Col, Form, InputGroup, Pagination, Row, Table } from 'react-bootstrap'
import { Search } from 'lucide-react'
import { EmptyState } from './Primitives'

export function DataTable({
  columns,
  data,
  searchPlaceholder = 'Search...',
  searchKeys = [],
  pageSize = 10,
  emptyTitle = 'No records found',
  emptyDescription = '',
  filterSlot = null,
}) {
  const [query, setQuery] = useState('')
  const [page, setPage] = useState(1)

  const filtered = useMemo(() => {
    if (!query.trim() || searchKeys.length === 0) return data
    const q = query.trim().toLowerCase()
    return data.filter((row) =>
      searchKeys.some((key) => String(row[key] ?? '').toLowerCase().includes(q)),
    )
  }, [data, query, searchKeys])

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize))
  const safePage = Math.min(page, totalPages)
  const pageRows = filtered.slice((safePage - 1) * pageSize, safePage * pageSize)

  return (
    <div>
      {(searchKeys.length > 0 || filterSlot) && (
        <Row className="g-2 mb-3 align-items-center">
          {searchKeys.length > 0 && (
            <Col md={5}>
              <InputGroup size="sm">
                <InputGroup.Text className="bg-white text-muted">
                  <Search size={14} />
                </InputGroup.Text>
                <Form.Control
                  placeholder={searchPlaceholder}
                  value={query}
                  onChange={(e) => {
                    setQuery(e.target.value)
                    setPage(1)
                  }}
                />
              </InputGroup>
            </Col>
          )}
          {filterSlot && <Col md={7} className="d-flex justify-content-md-end gap-2 flex-wrap">{filterSlot}</Col>}
        </Row>
      )}

      {pageRows.length === 0 ? (
        <EmptyState title={emptyTitle} description={emptyDescription} />
      ) : (
        <>
          <Table responsive hover className="kim-table mb-2">
            <thead>
              <tr>
                {columns.map((col) => (
                  <th key={col.key} className={col.className || ''}>{col.label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {pageRows.map((row, idx) => (
                <tr key={row.id || idx}>
                  {columns.map((col) => (
                    <td key={col.key} className={col.className || ''}>
                      {col.render ? col.render(row) : row[col.key]}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </Table>

          {totalPages > 1 && (
            <div className="d-flex justify-content-between align-items-center pt-2 border-top">
              <span className="text-muted small tabular-nums">
                Showing {(safePage - 1) * pageSize + 1}–{Math.min(safePage * pageSize, filtered.length)} of {filtered.length}
              </span>
              <Pagination size="sm" className="mb-0">
                <Pagination.Prev disabled={safePage <= 1} onClick={() => setPage(safePage - 1)} />
                <Pagination.Item active>{safePage}</Pagination.Item>
                <Pagination.Next disabled={safePage >= totalPages} onClick={() => setPage(safePage + 1)} />
              </Pagination>
            </div>
          )}
        </>
      )}
    </div>
  )
}
