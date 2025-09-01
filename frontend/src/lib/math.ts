export function equityToDrawdown(equity: number[]) {
  let peak = -Infinity
  const dd: number[] = []
  for (const e of equity) {
    peak = Math.max(peak, e)
    dd.push((e - peak) / (peak || 1))
  }
  return dd
}

