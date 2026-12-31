import '@testing-library/jest-dom'

// Minimal ResizeObserver polyfill for Recharts in jsdom
globalThis.ResizeObserver = class ResizeObserver {
  observe() {}
  unobserve() {}
  disconnect() {}
}

// Ensure deterministic localStorage in Node 25 + jsdom
const _store = new Map()
Object.defineProperty(globalThis, 'localStorage', {
  value: {
    getItem: (k) => (_store.has(String(k)) ? _store.get(String(k)) : null),
    setItem: (k, v) => {
      _store.set(String(k), String(v))
    },
    removeItem: (k) => {
      _store.delete(String(k))
    },
    clear: () => {
      _store.clear()
    },
  },
  configurable: true,
})

if (!window.matchMedia) {
  window.matchMedia = (query) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  })
}
