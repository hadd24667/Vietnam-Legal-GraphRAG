/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: "#4A90E2",
        "soft-blue": "#DCEEFF",
        "light-sky-blue": "#EAF6FF",
        "mint-accent": "#DDF7F2",
        "lavender-accent": "#EEF0FF",
        "soft-cyan": "#DFF6FF",
        "soft-coral": "#FFE5E0",
        "text-primary": "#1F2937",
        "text-secondary": "#5B6472",
        border: "#D9E6F2",
        panel: "#F8FBFF",
      },
    },
  },
  plugins: [
    require("@tailwindcss/typography"),
  ],
};
