import React from 'react'
export function Label({ className = '', children, ...props }: React.LabelHTMLAttributes<HTMLLabelElement>) {
  return <label className={`text-sm text-[var(--tv-muted)] ${className}`} {...props}>{children}</label>
}
export default Label

