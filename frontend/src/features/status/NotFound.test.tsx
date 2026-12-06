import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { expect, test } from 'vitest';

import { ROUTER_FUTURE } from '../../test/router-future';
import { NotFound } from './NotFound';

test('PDQ-G4: bilinmeyen rota sayfasının tek düzey-1 başlığı vardır', () => {
  render(
    <MemoryRouter future={ROUTER_FUTURE}>
      <NotFound />
    </MemoryRouter>,
  );
  expect(screen.getByRole('heading', { level: 1, name: 'Sayfa bulunamadı' })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Panele dön' })).toHaveAttribute('href', '/dashboard');
});
