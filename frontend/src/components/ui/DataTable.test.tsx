import { render, screen } from '@testing-library/react';
import { expect, test } from 'vitest';

import { DataTable } from './DataTable';

test('DataTable boş satırda emptyState gösterir', () => {
  render(<DataTable columns={[]} rows={[]} emptyState={<div>Boş</div>} />);
  expect(screen.getByText('Boş')).toBeInTheDocument();
});

interface Row {
  id: number;
  name: string;
}

test('DataTable başlıkları ve satırları çizer', () => {
  render(
    <DataTable<Row>
      columns={[{ key: 'name', header: 'Ad', cell: (r) => r.name }]}
      rows={[
        { id: 1, name: 'Alfa' },
        { id: 2, name: 'Beta' },
      ]}
      rowKey={(r) => r.id}
      emptyState={<div>Boş</div>}
    />,
  );
  expect(screen.getByRole('columnheader', { name: 'Ad' })).toBeInTheDocument();
  expect(screen.getByText('Alfa')).toBeInTheDocument();
  expect(screen.getByText('Beta')).toBeInTheDocument();
  expect(screen.queryByText('Boş')).not.toBeInTheDocument();
});

test('PDQ-G5: yatay kaydırma alanı adlandırılmış ve klavyeyle odaklanabilir bölgedir', () => {
  render(
    <DataTable<Row>
      columns={[{ key: 'name', header: 'Ad', cell: (r) => r.name }]}
      rows={[{ id: 1, name: 'Alfa' }]}
      rowKey={(r) => r.id}
      label="Proje listesi tablosu"
      emptyState={<div>Boş</div>}
    />,
  );
  const region = screen.getByRole('region', { name: 'Proje listesi tablosu' });
  expect(region).toHaveAttribute('tabindex', '0');
  expect(region).toContainElement(screen.getByRole('table'));
});
