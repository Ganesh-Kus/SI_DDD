export const tvDarkTemplate = {
  layout: {
    paper_bgcolor: 'var(--tv-bg)',
    plot_bgcolor: 'var(--tv-surface)',
    font: { color: 'var(--tv-text)', family: 'Inter, system-ui, -apple-system, Segoe UI, Roboto', size: 12 },
    hovermode: 'x unified',
    xaxis: {
      gridcolor: 'var(--tv-grid)',
      gridwidth: 0.6,
      zeroline: false,
      showspikes: true,
      spikemode: 'across+marker',
      spikecolor: 'var(--tv-muted)',
      spikethickness: 1,
      spikesnap: 'cursor'
    },
    yaxis: { gridcolor: 'var(--tv-grid)', gridwidth: 0.6, zeroline: false },
    hoverlabel: { bgcolor: 'rgba(19,26,35,0.95)', bordercolor: 'rgba(255,255,255,0.08)', font: { color: 'var(--tv-text)' } },
    showlegend: true,
    legend: { bgcolor: 'rgba(0,0,0,0)' },
    colorway: ['var(--tv-accent)', '#b388ff', '#80cbc4', '#ffab91', '#ffd54f']
  },
  config: {
    responsive: true,
    displaylogo: false,
    modeBarButtonsToRemove: ['select2d', 'lasso2d', 'toggleSpikelines', 'autoScale2d', 'zoomIn2d', 'zoomOut2d'],
    modeBarButtonsToAdd: ['toImage']
  }
}
