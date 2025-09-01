import React from 'react'
export function Badge({ className = '', variant, children }: { className?: string; variant?: string; children: React.ReactNode }) {
  return <span className={`inline-flex items-center px-2 py-0.5 text-xs rounded border border-white/10 ${className}`}>{children}</span>
}
export default Badge
