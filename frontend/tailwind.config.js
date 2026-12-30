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
          ivory: '#E8E0D0',
          plum: '#30232F',
          graphite: '#242728',
          copper: '#A87552',
          'copper-deep': '#855739',
          'copper-ink': '#68412A',
          'copper-light': '#C49A73',
          mineral: '#858875',
          'mineral-deep': '#3D4435',
          stone: '#C9BBA7',
          burgundy: '#713F4C',
        },
      },
      boxShadow: {
        'glow-copper': '0 0 40px -14px rgba(168, 117, 82, 0.35)',
        'paper': '0 28px 60px -38px rgba(48, 35, 47, 0.42)',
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
