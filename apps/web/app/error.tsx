"use client";

export default function ErrorPage({ reset }: { reset: () => void }) {
  return (
    <section className="health-panel stack" aria-labelledby="error-title">
      <h1 id="error-title">Status unavailable</h1>
      <p role="alert">The status page could not load.</p>
      <button className="button" type="button" onClick={reset}>Try again</button>
    </section>
  );
}
