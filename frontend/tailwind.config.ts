import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
    "./features/**/*.{ts,tsx}",
    "./lib/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: "#1c322f",
        muted: "#586964",
        line: "#dce2da",
        teal: "#116451",
        tealSoft: "#e2f0e7",
        amberSoft: "#fff7e4",
        coral: "#b2412b"
      },
      boxShadow: {
        material: "0 1px 2px rgba(38, 50, 56, 0.08), 0 6px 20px rgba(38, 50, 56, 0.06)"
      }
    }
  },
  plugins: []
};

export default config;
