import { usePreferences, type Theme } from "../../contexts/preferences";
import { Choice } from "../ui/Choice";

const THEMES: { value: Theme; label: string }[] = [
  { value: "light", label: "Light" },
  { value: "dark", label: "Dark" },
  { value: "system", label: "Automatic" },
];

export function Footer() {
  const { theme, setTheme } = usePreferences();
  return (
    <footer className="border-t border-line">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-4 py-6 sm:px-6">
        {/* The free OpenWeather plan requires this credit. */}
        <p className="text-sm text-muted">
          Weather data provided by{" "}
          <a href="https://openweathermap.org/" className="font-semibold text-ink underline">
            OpenWeather
          </a>
        </p>
        <Choice legend="Theme" options={THEMES} value={theme} onChange={setTheme} />
      </div>
    </footer>
  );
}
