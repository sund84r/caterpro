type LoadingScreenProps = {
  status?: string;
};

export function LoadingScreen({ status = "Preparing your menu..." }: LoadingScreenProps) {
  return (
    <div className="flex min-h-[70vh] flex-col items-center justify-center gap-4" role="status">
      <div className="soup-stage" aria-hidden="true">
        <span className="soup-bubble soup-bubble-a" />
        <span className="soup-bubble soup-bubble-b" />
        <span className="soup-bubble soup-bubble-c" />
        <svg className="soup-pot" viewBox="0 0 80 72">
          <path d="M14 30h52v16a16 16 0 0 1-16 16H30a16 16 0 0 1-16-16V30z" fill="rgb(var(--card))" stroke="currentColor" strokeWidth="2" />
          <rect x="12" y="24" width="56" height="8" rx="4" fill="currentColor" />
          <path d="M8 28h6M66 28h6" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
          <path d="M26 42c6 5 14 5 20 0" fill="none" stroke="rgb(var(--burgundy))" strokeWidth="2" strokeLinecap="round" />
        </svg>
      </div>
      {status ? <p className="text-sm text-ink/70">{status}</p> : null}
    </div>
  );
}
