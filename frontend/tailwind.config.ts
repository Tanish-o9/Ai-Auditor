import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        ink: "#17202E",
        slateMuted: "#566175",
        mist: "#F5F7FA",
        line: "#D9DEE7",
        cobalt: "#2448C9",
        done: "#1F7A55",
        missing: "#B93232",
        unverified: "#C98A12",
      },
      fontFamily: {
        sans: ["var(--font-ibm-sans)", "sans-serif"],
        mono: ["var(--font-ibm-mono)", "monospace"],
      },
    },
  },
  plugins: [],
};

export default config;
