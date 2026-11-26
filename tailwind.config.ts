import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "var(--bg-canvas)",
        surface: "var(--bg-surface)",
        inset: "var(--bg-inset)",
        ink: "var(--text-primary)",
        muted: "var(--text-muted)",
        hairline: "var(--border)",
        cobalt: "var(--primary)",
        teal: "var(--success)",
        amber: "var(--warning)",
        crimson: "var(--danger)",
      },
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "system-ui", "-apple-system", "sans-serif"],
        mono: ['"IBM Plex Mono"', "ui-monospace", "SFMono-Regular", "monospace"],
      },
    },
  },
  plugins: [],
} satisfies Config;
