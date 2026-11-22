import type { Config } from 'tailwindcss';

const config: Config = {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      fontFamily: {
        bengali: ['"Noto Sans Bengali"', '"Hind Siliguri"', 'sans-serif'],
      },
      colors: {
        // Spec category colors (§16.3)
        cat: {
          family: '#22c55e',
          social: '#3b82f6',
          power: '#f59e0b',
          powerAlt: '#8b5cf6',
          business: '#0f766e',
          conflict: '#ef4444',
        },
      },
    },
  },
  plugins: [],
};

export default config;
