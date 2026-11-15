export function LoadingScreen() {
  return (
    <main className="screen" role="status" aria-live="polite">
      <p className="muted">Cargando…</p>
    </main>
  );
}

interface ErrorProps {
  title?: string;
  message: string;
  onRetry?: () => void;
}

export function ErrorScreen({ title = "Algo salió mal", message, onRetry }: ErrorProps) {
  return (
    <main className="screen" role="alert">
      <h1>{title}</h1>
      <p>{message}</p>
      {onRetry && (
        <button className="button" onClick={onRetry}>
          Reintentar
        </button>
      )}
    </main>
  );
}
