import { describe, expect, it } from 'vitest';
import ko from './ko.json';
import { getLocale, setLocale } from './index';
import { SERVER_EXACT_MESSAGES, SERVER_MESSAGE_PATTERNS, translateServerMessage } from './server';

const dict = ko as Record<string, string>;

function inKorean<T>(fn: () => T): T {
  const before = getLocale();
  setLocale('ko', false);
  try {
    return fn();
  } finally {
    setLocale(before, false);
  }
}

describe('server message translation', () => {
  it('has a Korean entry for every known server message', () => {
    const keys = [...SERVER_EXACT_MESSAGES, ...SERVER_MESSAGE_PATTERNS.map(([, key]) => key)];
    expect(keys.filter((k) => !dict[k])).toEqual([]);
  });

  it('leaves messages in English when English is active', () => {
    expect(translateServerMessage('Agent not found')).toBe('Agent not found');
  });

  it('translates fixed and templated messages in Korean', () => {
    inKorean(() => {
      expect(translateServerMessage('Agent not found')).toBe('에이전트를 찾을 수 없어요');
      expect(translateServerMessage("Connector 'gmail' not found")).toBe("커넥터 'gmail'를 찾을 수 없어요");
      expect(translateServerMessage('Unsupported file type: .exe. Allowed: .pdf, .txt')).toBe(
        '지원하지 않는 파일 형식이에요: .exe. 허용되는 형식: .pdf, .txt',
      );
      expect(translateServerMessage('Ollama unreachable: connection refused')).toBe(
        'Ollama에 연결할 수 없어요: connection refused',
      );
    });
  });

  it('passes unknown messages and empty values through', () => {
    inKorean(() => {
      expect(translateServerMessage('Something new happened')).toBe('Something new happened');
      expect(translateServerMessage('')).toBe('');
      expect(translateServerMessage(undefined)).toBeUndefined();
    });
  });
});
