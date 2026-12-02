/** @type {import('tailwindcss').Config} */
// STOCKSENTRY design tokens. Semantic names, so components never hard-code hex values.
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ledger: { DEFAULT: "#202923", 700: "#2B352F", 600: "#38443D", 300: "#A3ADA6" },
        paper: "#F5F4F0",
        surface: "#FFFFFF",
        line: { DEFAULT: "#DCDFD8", strong: "#C5CAC1" },
        ink: { DEFAULT: "#1C2420", soft: "#626860", faint: "#646B66" },
        forest: { DEFAULT: "#28634E", dark: "#1F4F3E", tint: "#DDE8DF" },
        // amber.DEFAULT stays darker than the brand amber so amber text keeps 4.5:1 contrast
        amber: { DEFAULT: "#93591A", fill: "#B77928", tint: "#F6ECDB", line: "#E3C48F" },
        critical: { DEFAULT: "#A94740", tint: "#F6E4E2", line: "#E2B3AE" },
        info: { DEFAULT: "#35607F", tint: "#E3ECF2" },
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', "system-ui", "Segoe UI", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "Consolas", "monospace"],
        display: ['"Archivo Variable"', '"IBM Plex Sans"', "system-ui", "sans-serif"],
      },
      fontSize: {
        // 1.2 ratio scale; 14px is the base for dense data UIs
        xs: ["0.75rem", { lineHeight: "1rem" }],
        sm: ["0.8125rem", { lineHeight: "1.25rem" }],
        base: ["0.875rem", { lineHeight: "1.375rem" }],
        md: ["1rem", { lineHeight: "1.5rem" }],
        lg: ["1.25rem", { lineHeight: "1.75rem" }],
        xl: ["1.5rem", { lineHeight: "2rem" }],
        "2xl": ["1.875rem", { lineHeight: "2.25rem" }],
      },
      borderRadius: { DEFAULT: "4px", md: "6px" },
      boxShadow: { drawer: "-8px 0 24px rgba(20, 28, 24, 0.12)", pop: "0 6px 20px rgba(20, 28, 24, 0.14)" },
    },
  },
  plugins: [],
};
