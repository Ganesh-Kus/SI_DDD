import React from 'react'
type Props = React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: string; size?: string }
export function Button({ className = '', children, variant, size, ...props }: Props) {
  return (
    <button className={`px-2 py-1 rounded border border-white/10 hover:bg-white/5 ${className}`} {...props}>
      {children}
    </button>
  )
}
export default Button
