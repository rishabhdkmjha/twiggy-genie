import type { Config } from "tailwindcss";
export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: { extend: { colors: { brand: { 50: "#fff4ed", 100: "#ffe6d5", 500: "#f97316", 600: "#ea580c", 700: "#c2410c" } } } },
  plugins: [],
} satisfies Config;
