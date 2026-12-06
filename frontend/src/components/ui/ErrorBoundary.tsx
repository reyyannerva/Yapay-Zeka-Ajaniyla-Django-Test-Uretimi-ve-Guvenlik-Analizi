import { Component, type ErrorInfo, type ReactNode } from 'react';

import { Button } from './Button';
import { ErrorState } from './ErrorState';

/**
 * Tembel yüklenen sayfa parçası alınamadığında (ağ kesik ya da yeni sürüm yayınlandıktan sonra eski parça adları
 * sunucuda yok) tarayıcıların fırlattığı hatalar. Chromium, Safari ve Firefox iletileri.
 */
const CHUNK_ERROR = /Failed to fetch dynamically imported module|Importing a module script failed|error loading dynamically imported module/i;

export function isChunkLoadError(error: unknown): boolean {
  return error instanceof Error && CHUNK_ERROR.test(error.message);
}

export interface ErrorBoundaryProps {
  children: ReactNode;
  /** Değişince hata durumu sıfırlanır (ör. rota yolu: başka sayfaya geçişte yeniden denenir). */
  resetKey?: string;
  /** Test için; varsayılan tam sayfa yenileme. */
  onReload?: () => void;
}

interface State {
  error: Error | null;
  resetKey?: string;
}

/**
 * Bir sayfanın çizimi ya da parçasının yüklenmesi başarısız olursa uygulamanın tamamı boş beyaz sayfaya düşmez;
 * kullanıcıya anlaşılır bir ileti ve yenileme düğmesi gösterilir. Teknik ayrıntı (ileti, yığın) gösterilmez.
 */
export class ErrorBoundary extends Component<ErrorBoundaryProps, State> {
  state: State = { error: null, resetKey: this.props.resetKey };

  static getDerivedStateFromError(error: Error): Partial<State> {
    return { error };
  }

  static getDerivedStateFromProps(props: ErrorBoundaryProps, state: State): Partial<State> | null {
    if (props.resetKey !== state.resetKey) return { error: null, resetKey: props.resetKey };
    return null;
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // Yalnızca geliştirici konsoluna; kullanıcı arayüzüne ayrıntı sızdırılmaz.
    console.error('Arayüz hatası yakalandı', error, info.componentStack);
  }

  private reload = () => {
    (this.props.onReload ?? (() => window.location.reload()))();
  };

  render() {
    const { error } = this.state;
    if (!error) return this.props.children;
    const chunk = isChunkLoadError(error);
    return (
      <ErrorState
        title={chunk ? 'Sayfa yüklenemedi' : 'Bu bölüm görüntülenemedi'}
        description={chunk
          ? 'Uygulamanın yeni bir sürümü yayınlanmış ya da bağlantı kesilmiş olabilir. Bağlantınızı kontrol edip sayfayı yenileyin.'
          : 'Beklenmeyen bir hata oluştu. Sayfayı yenileyerek tekrar deneyebilirsiniz.'}
        action={<Button type="button" onClick={this.reload}>Sayfayı yenile</Button>}
      />
    );
  }
}
