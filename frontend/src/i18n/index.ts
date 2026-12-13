/**
 * Minimal i18n layer.
 *
 * Source strings are written in English and passed through `t()`, which
 * looks them up in the active locale's dictionary. Korean is the default
 * locale; English is the fallback, so a string missing from `ko.json`
 * simply renders in English instead of breaking the UI.
 *
 * Interpolation uses `{{name}}` placeholders:
 *   t('{{count}} messages', { count: 3 })  // -> '메시지 3개'
 *
 * Changing the locale reloads the page (see `setLocale`), so components can
 * call `t()` directly during render without subscribing to a store.
 */
import ko from './ko.json';

export type Locale = 'ko' | 'en';

export const LOCALES: { value: Locale; label: string }[] = [
  { value: 'ko', label: '한국어' },
  { value: 'en', label: 'English' },
];

// Unit tests assert on the English source strings, so they run in English.
export const DEFAULT_LOCALE: Locale =
  (import.meta as { env?: { MODE?: string } }).env?.MODE === 'test' ? 'en' : 'ko';
const STORAGE_KEY = 'openjarvis-locale';

const DICTIONARIES: Record<Locale, Record<string, string> | null> = {
  ko: ko as Record<string, string>,
  en: null,
};

function readStoredLocale(): Locale {
  try {
    const raw = typeof localStorage !== 'undefined' ? localStorage.getItem(STORAGE_KEY) : null;
    if (raw === 'ko' || raw === 'en') return raw;
  } catch {
    /* storage unavailable: use default */
  }
  return DEFAULT_LOCALE;
}

let current: Locale = readStoredLocale();

if (typeof document !== 'undefined') {
  document.documentElement.lang = current;
}

/**
 * Mirror the locale to the desktop shell so native text (tray menu, setup
 * progress and errors from the Rust side) follows the same setting. No-op in
 * the browser build.
 */
function syncNativeLocale(locale: Locale): void {
  if (typeof window === 'undefined' || !('__TAURI_INTERNALS__' in window)) return;
  import('@tauri-apps/api/core')
    .then(({ invoke }) => invoke('set_ui_locale', { locale }))
    .catch(() => {
      /* older desktop shells don't have the command */
    });
}

syncNativeLocale(current);

export function getLocale(): Locale {
  return current;
}

/** Persist the locale and reload so every string re-renders in it. */
export function setLocale(locale: Locale, reload = true): void {
  try {
    localStorage.setItem(STORAGE_KEY, locale);
  } catch {
    /* ignore */
  }
  current = locale;
  if (typeof document !== 'undefined') document.documentElement.lang = locale;
  syncNativeLocale(locale);
  if (reload && typeof window !== 'undefined') window.location.reload();
}

/** BCP 47 tag for Intl / toLocale*String calls. */
export function dateLocale(): string {
  return current === 'ko' ? 'ko-KR' : 'en-US';
}

export type TVars = Record<string, string | number | null | undefined>;

export function t(text: string, vars?: TVars): string {
  const dict = DICTIONARIES[current];
  let out = (dict && dict[text]) || text;
  if (vars) {
    out = out.replace(/\{\{\s*(\w+)\s*\}\}/g, (m, k: string) =>
      k in vars && vars[k] != null ? String(vars[k]) : m,
    );
  }
  return out;
}
