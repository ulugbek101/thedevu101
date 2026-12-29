// Theme colour from a CSS variable. Tailwind cannot make such a colour transparent
// on its own: themed("--paper") gives var(--paper) for bg-paper, a color-mix() for bg-paper/80.
const themed = (name) => ({ opacityVariable, opacityValue }) => {
  const isOpaque = opacityVariable || opacityValue === undefined;
  if (isOpaque) return `var(${name})`;
  return `color-mix(in srgb, var(${name}) ${opacityValue * 100}%, transparent)`;
};

/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: "class",
  content: [
    "./templates/**/*.html",
    "./app_main/templates/**/*.html",
    "./app_users/templates/**/*.html",
    "./content/templates/**/*.html",
    "./assets/js/**/*.js",
  ],
  theme: {
    extend: {
      // Semantic tokens map to CSS variables that flip in dark mode,
      // so `bg-paper` / `text-ink` etc. are theme-aware with no dark: variant.
      colors: {
        paper: themed("--paper"),
        paper2: themed("--paper-2"),
        paper3: themed("--paper-3"),
        ink: themed("--ink"),
        ink2: themed("--ink-2"),
        ink3: themed("--ink-3"),
        line: themed("--line"),
        line2: themed("--line-2"),
        accent: themed("--accent"),
        accent2: themed("--accent-2"),
        accentSoft: themed("--accent-soft"),
        accentInk: themed("--accent-ink"),
        amber: themed("--amber"),
        amberSoft: themed("--amber-soft"),
      },
      fontFamily: {
        serif: ['Newsreader', 'Georgia', 'Cambria', 'serif'],
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      maxWidth: {
        content: "1120px",
        prose2: "720px",
      },
      boxShadow: {
        soft: "0 1px 2px rgba(20,23,28,.04), 0 8px 30px rgba(20,23,28,.06)",
        lift: "0 1px 2px rgba(20,23,28,.05), 0 20px 50px rgba(20,23,28,.10)",
      },
    },
  },
  plugins: [],
};
