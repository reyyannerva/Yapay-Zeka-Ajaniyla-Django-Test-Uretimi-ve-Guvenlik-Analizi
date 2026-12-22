import { expect, test } from 'vitest';

import { safeReturnPath } from './returnPath';

const state = (pathname: unknown) => ({ from: { pathname } });

test('uygulama içi yol korunur', () => {
  expect(safeReturnPath(state('/projects/42'))).toBe('/projects/42');
  expect(safeReturnPath(state('/analyses/7/summary'))).toBe('/analyses/7/summary');
});

test('durum yoksa, giriş sayfasıysa veya yol geçersizse panoya dönülür', () => {
  expect(safeReturnPath(null)).toBe('/dashboard');
  expect(safeReturnPath({})).toBe('/dashboard');
  expect(safeReturnPath(state('/login'))).toBe('/dashboard');
  expect(safeReturnPath(state(42))).toBe('/dashboard');
  expect(safeReturnPath(state(''))).toBe('/dashboard');
});

// H8-05 / #62: react-router <6.30.7 / <7.18.3 açık yönlendirme (npm audit). Korunan "*" rotası saldırganın verdiği
// yolu "from" olarak saklar; protokole göreli ("//host") veya ters eğik çizgili ("/\host") yol dış siteye gider.
test.each([
  '//evil.example/x',
  '/\\evil.example',
  '/\\/evil.example',
  '\\\\evil.example',
  'https://evil.example',
  'javascript:alert(1)',
  '/%5Cevil.example',
  '/%2F%2Fevil.example',
  '/\tevil.example',
])('dış siteye çıkabilecek yol reddedilir: %s', (pathname) => {
  expect(safeReturnPath(state(pathname))).toBe('/dashboard');
});
