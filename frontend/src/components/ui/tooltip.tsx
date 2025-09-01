import React from 'react'
type AnyProps = { [k: string]: any, children: React.ReactNode }
export function TooltipProvider({ children }: AnyProps) { return <>{children}</> }
export function Tooltip({ children }: AnyProps) { return <>{children}</> }
export function TooltipTrigger({ children }: AnyProps) { return <>{children}</> }
export function TooltipContent({ children }: AnyProps) { return <div className="card p-1 text-xs">{children}</div> }
export default Tooltip
