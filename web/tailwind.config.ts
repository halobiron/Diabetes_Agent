import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{js,ts,jsx,tsx,mdx}",
    "./components/**/*.{js,ts,jsx,tsx,mdx}",
    "./lib/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
      },
      colors: {
        canvas: "#f4f6f8",
        panel: "#ffffff",
        ink: "#16243a",
        muted: "#53627a",
        line: "#d8dfe8",
        /** Viền ô nhập và nút: đủ 3:1 trên nền trắng. */
        control: "#8794a8",
        primary: { DEFAULT: "#1d5aa8", dark: "#174a8b", soft: "#e7eff9" },
        // Ba mức nguy cơ. `text` là bản đậm hơn của vàng để đọc được trên nền sáng.
        low: { DEFAULT: "#1b7a4b", soft: "#e4f2ea", text: "#14613b" },
        med: { DEFAULT: "#d79a1e", soft: "#fbf0d9", text: "#85560a" },
        high: { DEFAULT: "#b5382a", soft: "#fcecea", text: "#b5382a" },
      },
    },
  },
  plugins: [],
};

// Tailwind 3 clears require.cache on reload, but Node caches ES modules separately.
module.exports = config;
