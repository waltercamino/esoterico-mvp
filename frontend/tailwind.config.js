/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        mystic: {
          900: '#050507',
          800: '#0b0a10',
          gold: '#d4af37',
          light: '#f3e5ab',
          glow: 'rgba(212, 175, 55, 0.15)',
        },
      },
      boxShadow: {
        'glow-gold': '0 0 40px -10px rgba(212, 175, 55, 0.3)',
        'glow-inner': 'inset 0 0 20px rgba(212, 175, 55, 0.1)',
      },
      fontFamily: {
        sans: ['Manrope', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        display: ['"Cormorant Garamond"', 'Georgia', 'serif'],
      },
      keyframes: {
        'soft-pulse': {
          '0%, 100%': { opacity: '0.35' },
          '50%': { opacity: '0.75' },
        },
      },
      animation: {
        'soft-pulse': 'soft-pulse 4s ease-in-out infinite',
      },
    },
  },
  plugins: [],
}
