import { describe, expect, it } from 'vitest';

import css from '../index.css?raw';

/**
 * PDQ-G2 — tema belirteçlerinin WCAG 2.1 AA metin kontrastı (1.4.3, normal metin ≥ 4.5:1). Durum rozetleri 12 px
 * metin kullandığından büyük metin istisnası (3:1) uygulanmaz. Gerçek tarayıcı turunda (axe-core) açık temada
 * başarılı/başarısız/hata rozetleri 3.46–4.45 ölçülmüştü.
 */
function theme(name: string): Record<string, string> {
  const block = new RegExp(`data-theme='${name}'\\]\\s*\\{([\\s\\S]*?)\\}`).exec(css)?.[1] ?? '';
  return Object.fromEntries([...block.matchAll(/--([\w-]+):\s*(#[0-9a-fA-F]{6})/g)].map((m) => [m[1], m[2]]));
}

function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

const SURFACES = ['surface', 'surface-2', 'app-bg'];
const PAIRS: [string, string][] = [
  ...['pass', 'fail', 'error', 'timeout', 'process'].map((t): [string, string] => [t, `${t}-bg`]),
  ...['fg', 'muted', 'accent', 'pass', 'fail', 'error', 'timeout'].flatMap((t) => SURFACES.map((s): [string, string] => [t, s])),
  ['panel-fg', 'panel'], ['panel-muted', 'panel'], ['panel-muted', 'panel-2'], ['accent-fg', 'accent'], ['error-fg', 'error'],
];

describe.each(['light', 'dark'])('%s tema metin kontrastı (WCAG AA)', (name) => {
  const tokens = theme(name);
  it('belirteçler okundu', () => expect(Object.keys(tokens).length).toBeGreaterThan(20));
  it.each(PAIRS)('%s üzerinde %s ≥ 4.5', (fg, bg) => {
    expect(tokens[fg], fg).toBeDefined();
    expect(tokens[bg], bg).toBeDefined();
    expect(contrast(tokens[fg], tokens[bg])).toBeGreaterThanOrEqual(4.5);
  });
});
