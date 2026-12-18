/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      fontFamily: {
        heading: ['"Space Grotesk"', 'sans-serif'],
        sans: ['"Inter"', '-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'monospace'],
      },
      colors: {
        obsidian: '#050505',
        deep: '#0A0A0A',
        card: '#111111',
        gold: {
          DEFAULT: '#D8A84F',
          bright: '#FFD985',
          dark: '#8A6426',
        },
        ivory: '#F5F1E8',
        stone: '#9B9488',
      },
      borderRadius: {
        card: '1.25rem',
        btn: '0.875rem',
      },
      boxShadow: {
        gold: '0 0 24px rgba(216, 168, 79, 0.25)',
        'gold-sm': '0 0 16px rgba(216, 168, 79, 0.14)',
        card: '0 24px 80px rgba(0, 0, 0, 0.45)',
      },
    },
  },
  plugins: [],
};
