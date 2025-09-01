import type { Config } from 'tailwindcss'

export default {
  content: [
    './index.html',
    './src/**/*.{ts,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        tv: {
          bg: 'var(--tv-bg)',
          surface: 'var(--tv-surface)',
          grid: 'var(--tv-grid)',
          axis: 'var(--tv-axis)',
          text: 'var(--tv-text)',
          accent: 'var(--tv-accent)',
          up: 'var(--tv-up)',
          down: 'var(--tv-down)'
        }
      }
    }
  },
  plugins: []
} satisfies Config

