import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        canvas: "#F5F3EE",
        sidebar: "#FAF9F5",
        surface: "#FFFFFF",
        "muted-surface": "#EFECE5",
        border: "#E3DFD6",
        divider: "#ECE8E0",
        ink: "#1C1917",
        "secondary-ink": "#6B655D",
        "muted-ink": "#9A9389",
        accent: "#E6A82E",
        "accent-hover": "#D4961F",
        "accent-subtle": "#FDF6E3",
        "accent-ink": "#1C1917",
      },
      fontFamily: {
        sans: [
          "var(--font-inter)",
          "Inter",
          "'Plus Jakarta Sans'",
          "-apple-system",
          "BlinkMacSystemFont",
          "sans-serif",
        ],
        mono: [
          "var(--font-jetbrains-mono)",
          "'JetBrains Mono'",
          "ui-monospace",
          "SFMono-Regular",
          "monospace",
        ],
      },
      borderRadius: {
        card: "10px",
        control: "8px",
      },
    },
  },
  plugins: [],
};

export default config;
