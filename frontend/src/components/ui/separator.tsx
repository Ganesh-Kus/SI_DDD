export function Separator({ orientation = 'horizontal', className = '' }: { orientation?: 'horizontal'|'vertical'; className?: string }) {
  return <div className={`${orientation==='horizontal'?'h-px w-full':'w-px h-full'} bg-white/10 ${className}`} />
}
export default Separator
