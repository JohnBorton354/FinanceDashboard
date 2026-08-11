/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: '#4a90e2',
        success: '#44ff44',
        warning: '#ffaa00',
        danger: '#ff6b6b',
      }
    },
  },
  plugins: [],
}
