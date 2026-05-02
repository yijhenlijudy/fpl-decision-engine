type StatusBannerProps = {
  kind: "success" | "error" | null;
  message: string | null;
};

export function StatusBanner({ kind, message }: StatusBannerProps) {
  if (!message) {
    return null;
  }

  return <div className={`status-banner ${kind === "error" ? "status-banner--error" : "status-banner--success"}`}>{message}</div>;
}
