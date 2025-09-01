import React from 'react'
type GroupProps = React.HTMLAttributes<HTMLDivElement> & { direction?: 'horizontal'|'vertical' }
export const ResizablePanelGroup: React.FC<GroupProps> = ({ children, className = '', direction, ...props }) => (
  <div className={`grid ${direction==='horizontal'?'grid-cols-12':''} gap-2 ${className}`} {...props}>{children}</div>
)
type PanelProps = React.HTMLAttributes<HTMLDivElement> & { defaultSize?: number; minSize?: number; maxSize?: number }
export const ResizablePanel: React.FC<PanelProps> = ({ children, className = '', defaultSize, minSize, maxSize, ...props }) => (
  <div className={className} {...props}>{children}</div>
)
export const ResizableHandle: React.FC<{ withHandle?: boolean }> = () => <div className="w-full h-1 bg-white/10" />
