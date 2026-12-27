// Applies the saved theme before React loads. PreferencesProvider takes over from there.
// It is a file and not inline code, so that a strict Content-Security-Policy can allow it.
(() => {
  let theme = null;
  try {
    theme = localStorage.getItem("atmos.theme");
  } catch {
    // Storage is blocked. The system setting decides.
  }
  const systemIsDark = matchMedia("(prefers-color-scheme: dark)").matches;
  const isDark = theme === "dark" || (theme !== "light" && systemIsDark);
  document.documentElement.classList.toggle("dark", isDark);
})();
