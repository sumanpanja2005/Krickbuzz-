/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#050911",
          900: "#0A101D",
          800: "#101829",
          700: "#182238",
          600: "#22304D",
        },
        electric: {
          400: "#34F598",
          500: "#00E676",
          600: "#00C853",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "sans-serif"],
        display: ["Space Grotesk", "Inter", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      boxShadow: {
        glow: "0 0 24px rgba(0, 230, 118, 0.18)",
        "glow-sm": "0 0 12px rgba(0, 230, 118, 0.14)",
      },
    },
  },
  plugins: [],
};
