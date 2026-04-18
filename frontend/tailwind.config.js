/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#0f172a",
        mist: "#eff6ff",
        accent: "#0f766e",
        ember: "#b45309",
        cloud: "#f8fafc",
      },
      boxShadow: {
        lift: "0 24px 80px rgba(15, 23, 42, 0.18)",
      },
      fontFamily: {
        display: ["Space Grotesk", "sans-serif"],
        body: ["IBM Plex Sans", "sans-serif"],
      },
    },
  },
  plugins: [],
};
