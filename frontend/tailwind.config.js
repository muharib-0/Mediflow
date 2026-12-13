/** @type {import('tailwindcss').Config} */
// Mediflow design system: "Wayfinder × Bedside".
// Navy ink for text and selection, green for booking actions, tangerine only
// for small warm highlights. Department colours come from the API (each
// department has its own code colour), so they are not tokens here.
const ink = {
  50: '#f4f6f9', // page background
  100: '#eef1f6', // panels, table heads
  200: '#dce2ea', // borders
  300: '#c6cfdb',
  400: '#94a0b4',
  500: '#6b7690',
  600: '#5e6880', // secondary text
  700: '#3f4a63',
  800: '#26324d',
  900: '#15233f', // main text, selected states
  950: '#0e1830',
};

export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        ink,
        // Neutral scales re-tinted toward the navy ink, so every existing
        // gray/slate utility matches the palette.
        slate: ink,
        gray: ink,
        go: { 50: '#eef8f3', 100: '#dcf1e8', 500: '#10a072', 600: '#0c8a63', 700: '#0a7352', 800: '#085c42' },
        brand: { 50: '#eef8f3', 100: '#dcf1e8', 500: '#10a072', 600: '#0c8a63', 700: '#0a7352' },
        warm: { 50: '#fff4ee', 100: '#ffe7dc', 500: '#f2683a', 600: '#d9531f' },
        danger: { 50: '#fdf0ef', 100: '#fbe0dd', 600: '#c0392b', 700: '#a12f23' },
        caution: { 50: '#fff8eb', 100: '#feefc7', 600: '#b45309', 700: '#92400e' },
      },
      fontFamily: {
        sans: ['"DM Sans"', 'system-ui', '-apple-system', '"Segoe UI"', 'sans-serif'],
        display: ['"Bricolage Grotesque"', '"DM Sans"', 'system-ui', 'sans-serif'],
        sign: ['Archivo', '"Helvetica Neue"', 'Arial', 'sans-serif'],
      },
      boxShadow: {
        soft: '0 10px 28px rgba(21, 35, 63, 0.08)',
        lift: '0 16px 40px rgba(21, 35, 63, 0.12)',
      },
      borderRadius: {
        card: '20px',
      },
    },
  },
  plugins: [],
};
