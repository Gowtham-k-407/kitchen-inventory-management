import { createContext, useCallback, useContext, useState } from 'react'
import { Toast, ToastContainer } from 'react-bootstrap'
import { AlertCircle, CheckCircle2, Info } from 'lucide-react'

const ToastContext = createContext(null)

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([])

  const addToast = useCallback((message, variant = 'success', title = null) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
    setToasts((prev) => [...prev, { id, message, variant, title }])
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
    }, 4500)
  }, [])

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [])

  const iconFor = (variant) => {
    if (variant === 'danger') return <AlertCircle size={16} className="text-danger" />
    if (variant === 'info') return <Info size={16} className="text-primary" />
    return <CheckCircle2 size={16} className="text-success" />
  }

  return (
    <ToastContext.Provider value={{ addToast }}>
      {children}
      <ToastContainer position="bottom-end" className="p-3" style={{ zIndex: 1080 }}>
        {toasts.map((t) => (
          <Toast key={t.id} onClose={() => removeToast(t.id)} className="border shadow-sm bg-white">
            <Toast.Header closeButton className="bg-white border-bottom-0 pb-1">
              <span className="me-2 d-flex align-items-center">{iconFor(t.variant)}</span>
              <strong className="me-auto small text-dark">
                {t.title || (t.variant === 'danger' ? 'Error' : t.variant === 'info' ? 'Notice' : 'Success')}
              </strong>
            </Toast.Header>
            <Toast.Body className="pt-0 small text-secondary">{t.message}</Toast.Body>
          </Toast>
        ))}
      </ToastContainer>
    </ToastContext.Provider>
  )
}

export function useToast() {
  const ctx = useContext(ToastContext)
  if (!ctx) return { addToast: () => {} }
  return ctx
}
