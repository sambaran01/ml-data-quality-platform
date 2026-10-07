/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        kinetic: {
          orange: "var(--color-orange)",
          black: "var(--color-black)",
          white: "var(--color-white)",
        },
      },
      spacing: {
        0: "var(--space-0)",
        1: "var(--space-1)",
        2: "var(--space-2)",
        3: "var(--space-3)",
        4: "var(--space-4)",
        6: "var(--space-6)",
        8: "var(--space-8)",
        12: "var(--space-12)",
        16: "var(--space-16)",
      },
      fontFamily: {
        display: ["Archivo Black", "sans-serif"],
        mono: ["Space Mono", "monospace"],
        body: ["Inter", "sans-serif"],
      },
      fontSize: {
        xs: "var(--text-xs)",
        sm: "var(--text-sm)",
        base: "var(--text-base)",
        lg: "var(--text-lg)",
        xl: "var(--text-xl)",
        display: "var(--text-display)",
      },
      borderWidth: {
        kinetic: "var(--border-width)",
        focus: "var(--focus-width)",
      },
      transitionDuration: {
        kinetic: "var(--duration-fast)",
        marquee: "var(--duration-marquee)",
        spin: "var(--duration-spin)",
      },
    },
  },
  plugins: [],
};
