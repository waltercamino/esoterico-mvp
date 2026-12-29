/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        orathum: {
          deep: '#090F13',
          night: '#101B20',
          forest: '#182A2B',
          gold: '#B99A62',
          ivory: '#E9E0CD',
          burgundy: '#713F4C',
        },
        // Alias deprecated: mantener hasta completar la migración visual.
        mystic: {
          950: '#090F13',
          900: '#101B20',
          gold: '#B99A62',
          light: '#E9E0CD',
          glow: 'rgba(185, 154, 98, 0.15)',
        },
      },
      boxShadow: {
        'glow-gold': '0 0 40px -10px rgba(185, 154, 98, 0.35)',
        'glow-inner': 'inset 0 0 20px rgba(185, 154, 98, 0.12)',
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
