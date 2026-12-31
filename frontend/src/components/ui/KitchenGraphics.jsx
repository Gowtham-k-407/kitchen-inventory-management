export function KimBrandMark({ size = 32 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <rect width="36" height="36" rx="9" fill="#065f46" />
      <path
        d="M11 22.5V25C11 25.8284 11.6716 26.5 12.5 26.5H23.5C24.3284 26.5 25 25.8284 25 25V22.5"
        stroke="#ecfdf5"
        strokeWidth="2"
        strokeLinecap="round"
      />
      <path
        d="M10.5 20.5C8.84315 20.5 7.5 19.1569 7.5 17.5C7.5 15.9665 8.65066 14.7018 10.1359 14.5218C10.5858 11.9547 12.8253 10 15.52 10C16.5882 10 17.5844 10.3069 18.425 10.8376C19.2656 10.3069 20.2618 10 21.33 10C24.0247 10 26.2642 11.9547 26.7141 14.5218C28.1993 14.7018 29.35 15.9665 29.35 17.5C29.35 19.1569 28.0069 20.5 26.35 20.5H10.5Z"
        fill="#10b981"
        fillOpacity="0.25"
        stroke="#ecfdf5"
        strokeWidth="1.8"
        strokeLinejoin="round"
      />
      <path d="M14 23H22" stroke="#6ee7b7" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  )
}

export function KitchenHeroIllustration({ className = '' }) {
  return (
    <svg
      viewBox="0 0 420 260"
      fill="none"
      className={`w-100 h-auto ${className}`}
      role="img"
      aria-label="Kitchen inventory shelving, fresh ingredients, and demand trend graphic"
    >
      <rect x="8" y="8" width="404" height="244" rx="16" fill="#064e3b" />
      <rect x="24" y="24" width="372" height="212" rx="12" fill="#022c22" stroke="#047857" strokeWidth="1.5" />

      {/* Pantry Shelf 1 */}
      <line x1="42" y1="96" x2="226" y2="96" stroke="#34d399" strokeWidth="2.5" strokeLinecap="round" />
      <rect x="52" y="54" width="36" height="40" rx="6" fill="#065f46" stroke="#6ee7b7" strokeWidth="1.5" />
      <circle cx="70" cy="70" r="8" fill="#fbbf24" />
      <rect x="98" y="60" width="44" height="34" rx="6" fill="#047857" stroke="#6ee7b7" strokeWidth="1.5" />
      <path d="M108 76H132" stroke="#ecfdf5" strokeWidth="2" strokeLinecap="round" />
      <path d="M108 83H125" stroke="#a7f3d0" strokeWidth="2" strokeLinecap="round" />
      <rect x="152" y="50" width="58" height="44" rx="6" fill="#065f46" stroke="#34d399" strokeWidth="1.5" />
      <circle cx="170" cy="72" r="9" fill="#ef4444" fillOpacity="0.85" />
      <circle cx="191" cy="72" r="9" fill="#10b981" />

      {/* Pantry Shelf 2 */}
      <line x1="42" y1="168" x2="226" y2="168" stroke="#34d399" strokeWidth="2.5" strokeLinecap="round" />
      <rect x="54" y="126" width="52" height="40" rx="6" fill="#047857" stroke="#a7f3d0" strokeWidth="1.5" />
      <rect x="64" y="136" width="32" height="8" rx="3" fill="#ecfdf5" />
      <rect x="64" y="149" width="22" height="6" rx="3" fill="#6ee7b7" />
      <rect x="118" y="122" width="42" height="44" rx="6" fill="#065f46" stroke="#fbbf24" strokeWidth="1.5" />
      <path d="M139 132V146M139 152V154" stroke="#fbbf24" strokeWidth="2.5" strokeLinecap="round" />
      <rect x="170" y="130" width="44" height="36" rx="6" fill="#047857" stroke="#34d399" strokeWidth="1.5" />
      <path d="M180 148L188 156L203 140" stroke="#6ee7b7" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />

      {/* Demand Forecast & Analytics Panel */}
      <rect x="244" y="42" width="134" height="126" rx="10" fill="#065f46" stroke="#10b981" strokeWidth="1.5" />
      <text x="258" y="64" fill="#a7f3d0" fontSize="10" fontWeight="600" fontFamily="Inter, sans-serif">
        DEMAND TREND
      </text>
      <path
        d="M258 140L280 124L302 130L324 102L346 108L366 82"
        stroke="#34d399"
        strokeWidth="3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <circle cx="324" cy="102" r="4" fill="#fbbf24" />
      <circle cx="366" cy="82" r="4" fill="#ecfdf5" />

      {/* Bottom Status Strip */}
      <rect x="42" y="186" width="336" height="32" rx="8" fill="#065f46" />
      <circle cx="60" cy="202" r="5" fill="#10b981" />
      <text x="74" y="206" fill="#ecfdf5" fontSize="11" fontWeight="600" fontFamily="Inter, sans-serif">
        FEFO Active • Batch Expiry Monitored • Multi-Tenant Isolated
      </text>
    </svg>
  )
}

export function BusinessTypeGraphic({ type, active = false }) {
  const stroke = active ? '#065f46' : '#475569'
  const accent = active ? '#10b981' : '#94a3b8'

  if (type === 'PUSHCART' || type === 'FOOD_TRUCK' || type === 'FOOD_STALL') {
    return (
      <svg width="36" height="36" viewBox="0 0 36 36" fill="none" aria-hidden="true">
        <rect x="5" y="13" width="22" height="12" rx="3" stroke={stroke} strokeWidth="1.8" fill={active ? '#ecfdf5' : '#f8fafc'} />
        <path d="M4 13L7 7H25L28 13" stroke={stroke} strokeWidth="1.8" strokeLinejoin="round" />
        <circle cx="11" cy="28" r="2.8" stroke={accent} strokeWidth="1.8" />
        <circle cx="22" cy="28" r="2.8" stroke={accent} strokeWidth="1.8" />
        <path d="M27 17H31V25" stroke={stroke} strokeWidth="1.8" strokeLinecap="round" />
      </svg>
    )
  }

  if (type === 'CHAIN') {
    return (
      <svg width="36" height="36" viewBox="0 0 36 36" fill="none" aria-hidden="true">
        <rect x="4" y="12" width="12" height="18" rx="2" stroke={stroke} strokeWidth="1.8" fill={active ? '#ecfdf5' : '#f8fafc'} />
        <rect x="20" y="7" width="12" height="23" rx="2" stroke={stroke} strokeWidth="1.8" fill={active ? '#d1fae5' : '#f8fafc'} />
        <path d="M8 17H12M8 22H12M24 12H28M24 17H28M24 22H28" stroke={accent} strokeWidth="1.8" strokeLinecap="round" />
      </svg>
    )
  }

  if (type === 'CLOUD_KITCHEN') {
    return (
      <svg width="36" height="36" viewBox="0 0 36 36" fill="none" aria-hidden="true">
        <path
          d="M10 24H26C28.7614 24 31 21.7614 31 19C31 16.469 29.1195 14.3771 26.6788 14.0468C25.8473 10.5798 22.7289 8 19 8C14.5817 8 11 11.5817 11 16C11 16.178 11.0058 16.3547 11.0173 16.5298C8.73851 17.1394 7 19.2225 7 21.7C7 22.9703 8.02975 24 9.3 24H10Z"
          stroke={stroke}
          strokeWidth="1.8"
          fill={active ? '#ecfdf5' : '#f8fafc'}
        />
        <path d="M15 28H23" stroke={accent} strokeWidth="2" strokeLinecap="round" />
      </svg>
    )
  }

  return (
    <svg width="36" height="36" viewBox="0 0 36 36" fill="none" aria-hidden="true">
      <rect x="6" y="13" width="24" height="17" rx="2.5" stroke={stroke} strokeWidth="1.8" fill={active ? '#ecfdf5' : '#f8fafc'} />
      <path d="M4 13L8 7H28L32 13" stroke={stroke} strokeWidth="1.8" strokeLinejoin="round" />
      <rect x="14" y="21" width="8" height="9" rx="1" stroke={accent} strokeWidth="1.6" />
    </svg>
  )
}

export function EmptyPantryIllustration() {
  return (
    <svg width="72" height="58" viewBox="0 0 72 58" fill="none" className="mb-2" aria-hidden="true">
      <rect x="8" y="8" width="56" height="42" rx="8" fill="#f8fafc" stroke="#cbd5e1" strokeWidth="1.5" />
      <line x1="16" y1="26" x2="56" y2="26" stroke="#94a3b8" strokeWidth="1.8" strokeLinecap="round" />
      <line x1="16" y1="41" x2="56" y2="41" stroke="#94a3b8" strokeWidth="1.8" strokeLinecap="round" />
      <rect x="20" y="15" width="12" height="10" rx="2" fill="#d1fae5" stroke="#059669" strokeWidth="1.2" />
      <rect x="36" y="17" width="16" height="8" rx="2" fill="#e2e8f0" />
      <circle cx="28" cy="34" r="5" fill="#fef3c7" stroke="#d97706" strokeWidth="1.2" />
    </svg>
  )
}
