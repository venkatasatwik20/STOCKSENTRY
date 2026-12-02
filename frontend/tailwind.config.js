/** @type {import('tailwindcss').Config} */
// STOCKSENTRY design tokens. Semantic names, so components never hard-code hex values.
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ledger: { DEFAULT: "#1E2521", 700: "#29322D", 600: "#36413B", 300: "#9AA59F" },
        paper: "#F3F4F0",
        surface: "#FFFFFF",
        line: { DEFAULT: "#DCDFD8", strong: "#C5CAC1" },
        ink: { DEFAULT: "#1C2420", soft: "#4F5A54", faint: "#6E7872" },
        forest: { DEFAULT: "#2E6A4F", dark: "#23533D", tint: "#E3EEE7" },
        amber: { DEFAULT: "#9A5F0E", tint: "#F7ECD8", line: "#E3C48F" },
        critical: { DEFAULT: "#A8382D", tint: "#F6E3E0", line: "#E2B1AA" },
        info: { DEFAULT: "#35607F", tint: "#E3ECF2" },
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', "system-ui", "Segoe UI", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "Consolas", "monospace"],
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
