
"use client";

import { useEffect, useState } from "react";
import { alerts, observationsCsv, severities } from "../../lib/demo";

const stream = [...alerts].sort((a, b) =>
  a.time.localeCompare(b.time)
);

const sources = [...new Set(stream.map(event => event.source))];

export function TelemetryExplorer() {
  const [cursor, setCursor] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [source, setSource] = useState("");
  const [severity, setSeverity] = useState("");
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState("");

  const running = playing && cursor < stream.length;

  useEffect(() => {
    if (!running) return;

    const timer = window.setTimeout(() => {
      setCursor(n => Math.min(n + 1, stream.length));
    }, 1000 / speed);

    return () => window.clearTimeout(timer);
  }, [running, cursor, speed]);

  const received = stream.slice(0, cursor);

  const visible = received.filter(event =>
    (!source || event.source === source) &&
    (!severity || event.severity === severity) &&
    [event.id, event.title, event.asset, event.actor, event.indicator]
      .join(" ")
      .toLowerCase()
      .includes(query.trim().toLowerCase())
  ).reverse();

  const active =
    visible.find(event => event.id === selected) ?? visible[0];

  function togglePlayback() {
    if (running) {
      setPlaying(false);
      return;
    }

    if (cursor === stream.length) {
      setCursor(0);
      setSelected("");
    }

    setPlaying(true);
  }

  function exportCsv() {
    const url = URL.createObjectURL(
      new Blob([observationsCsv(visible)], {
        type: "text/csv;charset=utf-8"
      })
    );

    const link = document.createElement("a");
    link.href = url;
    link.download = "noctyrax-synthetic-telemetry.csv";
    link.click();

    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <>
      <div className="module-banner">
        <span className="mono">SYNTHETIC EVENT REPLAY</span>
        <p>
          Replay the existing fictional observations.
          No live collection or network connection.
          Playback speed controls the delay between records,
          not their original timestamps.
        </p>
      </div>

      <div className="module-kpis">
        <div>
          <span>Received</span>
          <strong>{cursor}/{stream.length}</strong>
        </div>

        <div>
          <span>Critical received</span>
          <strong>
            {received.filter(e => e.severity === "Critical").length}
          </strong>
        </div>

        <div>
          <span>Observed sources</span>
          <strong>
            {new Set(received.map(e => e.source)).size}
          </strong>
        </div>
      </div>

      <section className="demo-panel module-panel">
        <div className="panel-title">
          <h2>Replay controls</h2>

          <span className="mono" role="status">
            {cursor === stream.length
              ? "COMPLETE"
              : running
                ? "REPLAYING"
                : "PAUSED"}
          </span>
        </div>

        <div className="panel-content module-detail">
          <div className="row" style={{ flexWrap: "wrap" }}>
            <button
              type="button"
              className="button primary"
              onClick={togglePlayback}
            >
              {running
                ? "Pause"
                : cursor === stream.length
                  ? "Replay"
                  : "Play"}
            </button>

            <button
              type="button"
              className="button"
              disabled={cursor === stream.length}
              onClick={() => {
                setPlaying(false);
                setCursor(n => Math.min(n + 1, stream.length));
              }}
            >
              Next event
            </button>

            <button
              type="button"
              className="button"
              onClick={() => {
                setPlaying(false);
                setCursor(0);
                setSelected("");
              }}
            >
              Reset
            </button>

            <label>
              Speed{" "}
              <select
                className="field"
                value={speed}
                onChange={e => setSpeed(Number(e.target.value))}
              >
                {[0.5, 1, 2, 4].map(s => (
                  <option key={s} value={s}>
                    {s}×
                  </option>
                ))}
              </select>
            </label>
          </div>

          <label>
            Replay position
            <input
              type="range"
              min={0}
              max={stream.length}
              value={cursor}
              onChange={e => {
                setPlaying(false);
                setCursor(Number(e.target.value));
              }}
              style={{
                width: "100%",
                accentColor: "var(--accent)"
              }}
            />
          </label>

          <span className="mono muted">
            Scenario time: {received.at(-1)?.time ?? "—"} UTC
          </span>
        </div>
      </section>

      <div className="workspace-filters">
        <label>
          Search events
          <input
            className="field"
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder="ID, asset, indicator…"
          />
        </label>

        <label>
          Source
          <select
            className="field"
            value={source}
            onChange={e => setSource(e.target.value)}
          >
            <option value="">All sources</option>
            {sources.map(s => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>

        <label>
          Severity
          <select
            className="field"
            value={severity}
            onChange={e => setSeverity(e.target.value)}
          >
            <option value="">All severities</option>
            {severities.map(s => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>

        <button
          type="button"
          className="button"
          disabled={!visible.length}
          onClick={exportCsv}
        >
          Export CSV
        </button>
      </div>

      <div className="module-split">
        <section className="demo-panel module-panel">
          <div className="panel-title">
            <h2>Event stream</h2>
            <span className="mono muted">
              {visible.length} MATCHES
            </span>
          </div>

          <div className="table-scroll">
            <table className="module-table">
              <thead>
                <tr>
                  <th scope="col">Observation</th>
                  <th scope="col">Severity</th>
                  <th scope="col">Source</th>
                  <th scope="col">UTC</th>
                </tr>
              </thead>

              <tbody>
                {visible.map(e => (
                  <tr
                    key={e.id}
                    data-selected={active?.id === e.id}
                  >
                    <td>
                      <span className="mono muted">{e.id}</span>
                      <br />
                      <button
                        type="button"
                        className="record"
                        aria-pressed={active?.id === e.id}
                        onClick={() => setSelected(e.id)}
                      >
                        {e.title}
                      </button>
                    </td>

                    <td>
                      <span
                        className="badge"
                        data-tone={e.severity.toLowerCase()}
                      >
                        {e.severity}
                      </span>
                    </td>

                    <td>{e.source}</td>
                    <td className="mono">{e.time}</td>
                  </tr>
                ))}
              </tbody>
            </table>

            {!visible.length && (
              <p className="empty-state">
                {cursor
                  ? "No events match your filters."
                  : "Press Play or Next event to begin."}
              </p>
            )}
          </div>
        </section>

        <section className="demo-panel module-panel">
          <div className="panel-title">
            <h2>Event inspector</h2>
            <span className="mono muted">JSON</span>
          </div>

          {active ? (
            <pre className="report-preview">
              {JSON.stringify(
                { dataset: "SYNTHETIC", ...active },
                null,
                2
              )}
            </pre>
          ) : (
            <p className="empty-state">No selected event.</p>
          )}
        </section>
      </div>

      <section className="demo-panel module-panel">
        <div className="panel-title">
          <h2>Severity distribution</h2>
          <span className="mono muted">ALL RECEIVED</span>
        </div>

        <div className="panel-content bars">
          {severities.map(s => {
            const count = received.filter(
              e => e.severity === s
            ).length;

            return (
              <div className="report-bar" key={s}>
                <span>{s}</span>
                <progress
                  aria-label={`${s} received`}
                  value={count}
                  max={Math.max(received.length, 1)}
                />
                <span className="mono">{count}</span>
              </div>
            );
          })}
        </div>
      </section>
    </>
  );
}
