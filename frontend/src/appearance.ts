export type ThemePreference = 'system' | 'light' | 'dark';

const themeKey = 'pilotodin-theme-v1';
const themeChanged = 'pilotodin:theme-changed';
let preference: ThemePreference = 'system';
let systemTheme: MediaQueryList | undefined;

export function parseTheme(value: unknown): ThemePreference {
  return value === 'light' || value === 'dark' ? value : 'system';
}

function applyTheme() {
  document.documentElement.dataset.theme = preference === 'system'
    ? (systemTheme?.matches ? 'dark' : 'light') : preference;
  window.dispatchEvent(new Event(themeChanged));
}

export function initializeAppearance() {
  systemTheme = window.matchMedia?.('(prefers-color-scheme: dark)');
  try { preference = parseTheme(localStorage.getItem(themeKey)); }
  catch { preference = 'system'; }
  applyTheme();
  systemTheme?.addEventListener('change', () => {
    if (preference === 'system') applyTheme();
  });
  window.addEventListener('storage', event => {
    if (event.key === themeKey || event.key === null) {
      preference = parseTheme(event.newValue);
      applyTheme();
    }
  });
}

export function currentTheme() { return preference; }

export function setTheme(theme: ThemePreference): boolean {
  preference = theme;
  applyTheme();
  try { localStorage.setItem(themeKey, theme); return true; }
  catch { return false; }
}

export function subscribeToTheme(listener: () => void) {
  window.addEventListener(themeChanged, listener);
  return () => window.removeEventListener(themeChanged, listener);
}
