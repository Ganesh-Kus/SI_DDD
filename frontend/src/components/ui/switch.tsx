import React from 'react'
type Props = React.InputHTMLAttributes<HTMLInputElement> & { onCheckedChange?: (v: boolean) => void }
export function Switch({ checked, onCheckedChange, className = '', ...props }: Props) {
  return <input className={className} type="checkbox" checked={checked} onChange={e => onCheckedChange?.(e.target.checked)} {...props} />
}
export default Switch
