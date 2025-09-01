import React from 'react'
type AnyProps = { [k: string]: any, children?: React.ReactNode }
export function DropdownMenu({ children }: AnyProps) { return <div className="relative inline-block">{children}</div> }
export function DropdownMenuTrigger({ children }: AnyProps) { return <div>{children}</div> }
export function DropdownMenuContent({ children }: AnyProps) { return <div className="absolute mt-1 right-0 card p-1 z-50">{children}</div> }
export function DropdownMenuItem({ children }: AnyProps) { return <div className="px-2 py-1 hover:bg-white/5 cursor-pointer text-sm">{children}</div> }
export function DropdownMenuLabel({ children }: AnyProps) { return <div className="px-2 py-1 text-xs text-[var(--tv-muted)]">{children}</div> }
export function DropdownMenuSeparator(_: AnyProps) { return <div className="h-px bg-white/10 my-1" /> }
export default DropdownMenu
