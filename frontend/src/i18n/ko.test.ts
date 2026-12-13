import { describe, expect, it } from 'vitest';
import ko from './ko.json';
import { t, setLocale, getLocale } from './index';

const dict = ko as Record<string, string>;

// Every source file (tests and the i18n module itself excluded) as raw text.
const sources = import.meta.glob(['../**/*.{ts,tsx}', '!../**/*.test.{ts,tsx}', '!./**'], {
  query: '?raw',
  import: 'default',
  eager: true,
}) as Record<string, string>;

function decode(literal: string): string {
  return literal
    .replace(/\\u([0-9a-fA-F]{4})/g, (_, h) => String.fromCharCode(parseInt(h, 16)))
    .replace(/\\(['"\\])/g, '$1')
    .replace(/\\n/g, '\n');
}

function literalKeys(): { file: string; key: string }[] {
  const out: { file: string; key: string }[] = [];
  const re = /\bt\(\s*(['"])((?:\\.|(?!\1).)*)\1/g;
  for (const [file, text] of Object.entries(sources)) {
    for (const m of text.matchAll(re)) out.push({ file, key: decode(m[2]) });
  }
  return out;
}

const placeholders = (s: string) => [...s.matchAll(/\{\{\s*(\w+)\s*\}\}/g)].map((m) => m[1]).sort();

describe('Korean dictionary', () => {
  it('has a translation for every literal t() key in the UI', () => {
    const missing = literalKeys()
      .filter(({ key }) => key.trim() && !(key in dict))
      .map(({ file, key }) => `${file}: ${key}`);
    expect(missing).toEqual([]);
  });

  it('keeps the same {{placeholders}} as the English source', () => {
    const mismatched = Object.entries(dict)
      .filter(([en, kr]) => placeholders(en).join() !== placeholders(kr).join())
      .map(([en]) => en);
    expect(mismatched).toEqual([]);
  });

  it('translates and interpolates when Korean is active', () => {
    const before = getLocale();
    setLocale('ko', false);
    expect(t('Settings')).toBe('설정');
    expect(t('{{n}}m ago', { n: 5 })).toBe('5분 전');
    expect(t('a string with no translation')).toBe('a string with no translation');
    setLocale(before, false);
    expect(t('Settings')).toBe(before === 'ko' ? '설정' : 'Settings');
  });
});
