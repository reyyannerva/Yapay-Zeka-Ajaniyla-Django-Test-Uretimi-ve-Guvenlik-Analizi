import { expect, test } from 'vitest';

import { errorMessage, flattenFieldErrors } from './errors';

// H6-02 / #46: backend standart hata gövdesi (code/detail/errors) + geriye dönük uyumlu üst düzey alanlar.
test('standart gövdedeki code/detail/errors/request_id alan hatası sayılmaz', () => {
  const body = {
    code: 'validation_error',
    detail: 'Gönderilen veriler doğrulanamadı.',
    errors: { llm_model: ['İzinli değil.'] },
    llm_model: ['İzinli değil.'],
  };
  expect(flattenFieldErrors(body)).toEqual({ llm_model: 'İzinli değil.' });
});

test('iç içe alan hataları nokta yoluyla düzleştirilir; iç içe "code" alanı korunur', () => {
  const body = {
    code: 'validation_error',
    detail: 'x',
    specification: { method: ['"HEAD" geçerli bir seçim değil.'], code: ['iç alan'] },
  };
  expect(flattenFieldErrors(body)).toEqual({
    'specification.method': '"HEAD" geçerli bir seçim değil.',
    'specification.code': 'iç alan',
  });
});

test('yalnızca detail/code içeren 400 gövdesi alan hatası üretmez (genel mesaj gösterilir)', () => {
  expect(flattenFieldErrors({ code: 'parse_error', detail: 'İstek gövdesi geçerli bir JSON değil.' })).toEqual({});
});

test('eski (H5-03) gövde biçimi aynı sonucu verir', () => {
  expect(flattenFieldErrors({ name: ['Bu alan zorunlu.'] })).toEqual({ name: 'Bu alan zorunlu.' });
});

test('409 aktif analiz yanıtında sunucunun güvenli mesajı gösterilir', () => {
  const err = { status: 409, body: { code: 'active_run_exists', detail: 'Bu proje için zaten aktif (sonlanmamış) bir analiz var.' } };
  expect(errorMessage(err)).toBe('Bu proje için zaten aktif (sonlanmamış) bir analiz var.');
});

// H8-02 / #59: backend'in güvenli kataloğundaki 5xx kodları anlamlı mesaja çevrilir (metin istemcide yazılır).
test('5xx bilinen kodlar anlaşılır mesaj verir; bilinmeyen kod genel mesajda kalır', () => {
  const e = (status: number, code?: string) => ({ status, body: { detail: 'genel', ...(code ? { code } : {}) } });
  expect(errorMessage(e(503, 'llm_provider_unavailable'))).toMatch(/LLM sağlayıcısı sunucuda yapılandırılmamış/);
  expect(errorMessage(e(503, 'sandbox_unavailable'))).toMatch(/sandbox/i);
  expect(errorMessage(e(503, 'queue_unavailable'))).toMatch(/kuyruğa alınamadı/);
  expect(errorMessage(e(503, 'service_unavailable'))).toMatch(/Servis şu anda kullanılamıyor/);
  expect(errorMessage(e(500))).toMatch(/beklenmeyen bir hata/);
  expect(errorMessage(e(503, 'bilinmeyen_kod'))).toMatch(/beklenmeyen bir hata/);
  expect(errorMessage(e(503, '__proto__'))).toMatch(/beklenmeyen bir hata/);
  expect(errorMessage(e(503, 'toString'))).toMatch(/beklenmeyen bir hata/);
});
