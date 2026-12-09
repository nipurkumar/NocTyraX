"use client";
export default function ErrorPage({ reset }: { reset: () => void }) { return <section className="wrap health-panel stack" aria-labelledby="error-title"><h1 id="error-title">Page unavailable</h1><p role="alert">The page could not load.</p><button className="button" type="button" onClick={reset}>Try again</button><a href="/">Return home</a></section>; }
