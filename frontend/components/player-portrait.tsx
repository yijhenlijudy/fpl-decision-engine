type PlayerPortraitProps = {
  src?: string | null;
  alt: string;
  name: string;
  size?: "sm" | "md" | "lg";
};

function initialsFromName(name: string): string {
  const parts = name
    .split(" ")
    .map((part) => part.trim())
    .filter(Boolean);
  if (!parts.length) {
    return "PL";
  }
  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase();
  }
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function PlayerPortrait({ src, alt, name, size = "md" }: PlayerPortraitProps) {
  const initials = initialsFromName(name);

  return (
    <div className={`player-portrait player-portrait--${size}`}>
      {src ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img src={src} alt={alt} loading="lazy" />
      ) : (
        <div className="player-portrait__fallback" aria-label={alt}>
          <span>{initials}</span>
        </div>
      )}
    </div>
  );
}
