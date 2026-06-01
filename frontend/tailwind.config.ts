import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        background: "#080b0f",
        foreground: "#e7edf4",
        border: "#26313d",
        muted: "#94a3b8",
        panel: "#111820",
        accent: "#2dd4bf",
        danger: "#fb7185",
        warning: "#f59e0b",
      },
      boxShadow: {
        panel: "0 1px 2px rgba(0, 0, 0, 0.35), 0 12px 32px rgba(0, 0, 0, 0.18)",
      },
    },
  },
  plugins: [],
} satisfies Config;
