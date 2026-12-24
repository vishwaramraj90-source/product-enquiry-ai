/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        navy: "#0F172A",
        brand: {
          DEFAULT: "#7C3AED",
          light: "#EDE9FE",
          dark: "#5B21B6",
        },
        accent: "#6366F1",
      },
      boxShadow: {
        soft: "0 10px 30px -12px rgba(124, 58, 237, 0.18)",
      },
    },
  },
  plugins: [],
};
