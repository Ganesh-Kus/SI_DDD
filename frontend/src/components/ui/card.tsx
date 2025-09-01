import React from 'react'
export function Card({ className = '', children }: { className?: string; children: React.ReactNode }) {
  return <div className={`card ${className}`}>{children}</div>
}
export function CardHeader({ className = '', children }: { className?: string; children: React.ReactNode }) {
  return <div className={`px-3 py-2 border-b border-white/10 ${className}`}>{children}</div>
}
export function CardTitle({ className = '', children }: { className?: string; children: React.ReactNode }) {
  return <div className={`text-sm font-semibold ${className}`}>{children}</div>
}
export function CardContent({ className = '', children }: { className?: string; children: React.ReactNode }) {
  return <div className={`p-3 ${className}`}>{children}</div>
}
export default Card

