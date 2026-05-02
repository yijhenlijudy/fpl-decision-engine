"use client";

type GlobalErrorPageProps = {
  error: Error & { digest?: string };
  reset: () => void;
};

export default function GlobalErrorPage({ error, reset }: GlobalErrorPageProps) {
  return (
    <html lang="en">
      <body>
        <main style={{ padding: "2rem", fontFamily: "Helvetica, Arial, sans-serif" }}>
          <h1>Application error</h1>
          <p>{error.message || "A global rendering error occurred."}</p>
          <button type="button" onClick={reset}>
            Reload section
          </button>
        </main>
      </body>
    </html>
  );
}
