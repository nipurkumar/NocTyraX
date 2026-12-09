
"use client";

import Link from "next/link";
import { useState } from "react";
import {
  alerts, cases, severities,
  type Severity, type ReviewState,
} from "../../lib/demo";

const colors: Record<Severity, string> = {
  Critical: "#fb7185",
  High: "#fb923c",
  Medium: "#facc15",
  Low: "#38bdf8",
};

const W = 780, H = 500;

const assets = [...new Set(alerts.map(a => a.asset))];

const hubs = assets.map((asset, i) => {
  const angle =
    -Math.PI / 2 + i * 2 * Math.PI / assets.length;

  return {
    asset,
    x: W / 2 + 218 * Math.cos(angle),
    y: H / 2 + 145 * Math.sin(angle),
  };
});

const signals = hubs.flatMap(hub => {
  const records = alerts.filter(a => a.asset === hub.asset);

  return records.map((alert, i) => {
    const angle =
      -Math.PI / 2 + i * 2 * Math.PI / records.length;

    return {
      alert,
      hub,
      x: hub.x + 72 * Math.cos(angle),
      y: hub.y + 72 * Math.sin(angle),
    };
  });
});

export function ThreatMap({
  reviewed,
  onInspect,
}: {
  reviewed: ReviewState;
  onInspect: (id: string) => void;
}) {
  const [severity, setSeverity] = useState("");
  const [caseId, setCaseId] = useState("");
  const [onlyOpen, setOnlyOpen] = useState(false);
  const [selected, setSelected] = useState("");
  const [motion, setMotion] = useState(false);

  const visible = signals.filter(({ alert: a }) =>
    (!severity || a.severity === severity) &&
    (!caseId || a.caseId === caseId) &&
    (!onlyOpen || !reviewed[a.id])
  );

  const active =
    visible.find(s => s.alert.id === selected) ?? visible[0];

  const a = active?.alert;

  return (
    <>
      <div className="module-banner">
        <span className="mono">
          SYNTHETIC / LOGICAL TOPOLOGY
        </span>
        <p>
          Explore fictional observations grouped by asset.
          Positions and connections do not indicate geography,
          attack direction or verified compromise.
        </p>
      </div>

      {/* Dynamic metrics */}

      <div className="module-kpis">
        <div>
          <span>Visible signals</span>
          <strong>{visible.length}</strong>
        </div>

        <div>
          <span>Asset clusters</span>
          <strong>
            {new Set(visible.map(s => s.alert.asset)).size}
          </strong>
        </div>

        <div>
          <span>Unreviewed critical</span>
          <strong>
            {visible.filter(s =>
              s.alert.severity === "Critical" &&
              !reviewed[s.alert.id]
            ).length}
          </strong>
        </div>
      </div>

      {/* Intelligence filters */}

      <div className="workspace-filters">
        <label>
          Severity
          <select
            className="field"
            value={severity}
            onChange={e => setSeverity(e.target.value)}
          >
            <option value="">All severities</option>
            {severities.map(s => <option key={s}>{s}</option>)}
          </select>
        </label>

        <label>
          Investigation
          <select
            className="field"
            value={caseId}
            onChange={e => setCaseId(e.target.value)}
          >
            <option value="">All cases</option>
            {cases.map(c => (
              <option key={c.id} value={c.id}>{c.id}</option>
            ))}
          </select>
        </label>

        <label className="studio-check">
          <input
            type="checkbox"
            checked={onlyOpen}
            onChange={e => setOnlyOpen(e.target.checked)}
          />
          Unreviewed only
        </label>

        <button
          className="button"
          type="button"
          onClick={() => {
            setSeverity("");
            setCaseId("");
            setOnlyOpen(false);
            setSelected("");
          }}
        >
          Reset filters
        </button>
      </div>

      <div className="ntx-radar-layout">

        {/* Interactive radar */}

        <section className="demo-panel studio-panel">
          <div className="panel-title">
            <h2>Signal radar</h2>

            <button
              type="button"
              className="button"
              aria-pressed={motion}
              onClick={() => setMotion(m => !m)}
            >
              {motion ? "Pause motion" : "Enable motion"}
            </button>
          </div>

          <div className="ntx-radar-scroll">
            <div
              className="ntx-radar-stage"
              data-motion={motion}
            >
              <svg
                viewBox={`0 0 ${W} ${H}`}
                aria-hidden="true"
              >
                <defs>
                  <pattern
                    id="ntx-radar-grid"
                    width="26"
                    height="26"
                    patternUnits="userSpaceOnUse"
                  >
                    <path
                      d="M26 0H0V26"
                      fill="none"
                      stroke="#d7f467"
                      strokeOpacity=".06"
                    />
                  </pattern>

                  <radialGradient id="ntx-radar-halo">
                    <stop
                      stopColor="#d7f467"
                      stopOpacity=".09"
                    />
                    <stop
                      offset="1"
                      stopColor="#d7f467"
                      stopOpacity="0"
                    />
                  </radialGradient>
                </defs>

                <rect
                  width={W}
                  height={H}
                  fill="url(#ntx-radar-grid)"
                />

                <circle
                  cx="390"
                  cy="250"
                  r="240"
                  fill="url(#ntx-radar-halo)"
                />

                {[60, 120, 180, 240].map(r => (
                  <circle
                    key={r}
                    cx="390"
                    cy="250"
                    r={r}
                    fill="none"
                    stroke="#d7f467"
                    strokeOpacity=".12"
                    strokeDasharray="3 7"
                  />
                ))}

                <path
                  d="M390 10V490M30 250H750"
                  stroke="#d7f467"
                  strokeOpacity=".12"
                />

                {/* Radar sweep */}

                <g className="ntx-radar-sweep">
                  <path
                    d="M390 250 L390 10 A240 240 0 0 1 528 54 Z"
                    fill="#d7f467"
                    fillOpacity=".065"
                  />
                  <path
                    d="M390 250V10"
                    stroke="#d7f467"
                    strokeOpacity=".45"
                  />
                </g>

                {/* Observation relationships */}

                {visible.map(s => (
                  <path
                    key={s.alert.id}
                    d={`M${s.hub.x} ${s.hub.y} L${s.x} ${s.y}`}
                    stroke={colors[s.alert.severity]}
                    strokeOpacity={
                      a?.id === s.alert.id ? .9 : .35
                    }
                    strokeWidth={
                      a?.id === s.alert.id ? 2 : 1
                    }
                    strokeDasharray="4 7"
                    className={
                      a?.id === s.alert.id
                        ? "ntx-radar-link"
                        : undefined
                    }
                  />
                ))}

                {/* Asset clusters */}

                {hubs.map(h => {
                  const count = visible.filter(
                    s => s.alert.asset === h.asset
                  ).length;

                  return (
                    <g
                      key={h.asset}
                      opacity={count ? 1 : .3}
                    >
                      <circle
                        cx={h.x}
                        cy={h.y}
                        r="48"
                        fill="#20291a"
                        stroke="#647347"
                      />

                      <text
                        x={h.x}
                        y={h.y - 5}
                        fill="#efffc2"
                        textAnchor="middle"
                        fontSize="10"
                      >
                        {h.asset}
                      </text>

                      <text
                        x={h.x}
                        y={h.y + 12}
                        fill="#b3b8aa"
                        textAnchor="middle"
                        fontSize="10"
                      >
                        {count} signals
                      </text>
                    </g>
                  );
                })}

                <text
                  x="18"
                  y="24"
                  fill="#b3b8aa"
                  fontSize="10"
                >
                  NTX / ASSET TOPOLOGY
                </text>

                <text
                  x="762"
                  y="482"
                  textAnchor="end"
                  fill="#b3b8aa"
                  fontSize="10"
                >
                  ILLUSTRATIVE / NOT GEOGRAPHIC
                </text>
              </svg>

              {/* Accessible interactive signal nodes */}

              {visible.map(s => (
                <button
                  key={s.alert.id}
                  type="button"
                  className="ntx-radar-node"
                  style={{
                    left: `${s.x / W * 100}%`,
                    top: `${s.y / H * 100}%`,
                    borderColor: colors[s.alert.severity],
                  }}
                  aria-label={
                    `${s.alert.id}, ${s.alert.severity}, ${s.alert.title}`
                  }
                  aria-pressed={a?.id === s.alert.id}
                  onClick={() => setSelected(s.alert.id)}
                >
                  <span
                    className="ntx-radar-dot"
                    style={{
                      background: colors[s.alert.severity],
                    }}
                  />
                  {s.alert.id.slice(4)}
                </button>
              ))}
            </div>
          </div>

          <div className="ntx-radar-legend">
            {severities.map(s => (
              <span key={s}>
                <i style={{ background: colors[s] }} />
                {s}
              </span>
            ))}
          </div>

          <p className="module-note">
            Select a signal on the map or in the list below.
            Motion is optional and respects reduced-motion
            settings.
          </p>
        </section>

        {/* Intelligence inspector */}

        <section className="demo-panel studio-panel">
          <div className="panel-title">
            <h2>Intelligence inspector</h2>
          </div>

          <div className="panel-content studio-content">
            {a ? (
              <>
                <span
                  className="badge"
                  data-tone={a.severity.toLowerCase()}
                >
                  {a.severity}
                </span>

                <span className="mono muted">
                  {a.id} · {a.time} UTC
                </span>

                <h3>{a.title}</h3>
                <p className="muted">{a.summary}</p>

                <dl className="ntx-radar-details">
                  {[
                    ["Asset", a.asset],
                    ["Identity", a.actor],
                    ["Source", a.source],
                    ["Indicator", a.indicator],
                    ["Case", a.caseId],
                    [
                      "Review",
                      reviewed[a.id] ? "Reviewed" : "Unreviewed",
                    ],
                  ].map(([label, value]) => (
                    <div key={label}>
                      <dt>{label}</dt>
                      <dd>{value}</dd>
                    </div>
                  ))}
                </dl>

                <div className="studio-summary">
                  <span className="mono muted">
                    SUGGESTED REVIEW
                  </span>
                  <p>{a.next}</p>
                </div>

                <Link
                  href="/demo/alerts"
                  className="button primary"
                  onClick={() => onInspect(a.id)}
                >
                  Inspect in alert queue ↗
                </Link>
              </>
            ) : (
              <p role="status">
                No signals match the filters.
              </p>
            )}
          </div>
        </section>
      </div>

      {/* Accessible signal index */}

      <section className="demo-panel studio-panel">
        <div className="panel-title">
          <h2>Signal index</h2>

          <span className="mono muted">
            {visible.length} RECORDS
          </span>
        </div>

        <div className="panel-content ntx-radar-index">
          {visible.map(s => (
            <button
              key={s.alert.id}
              className="studio-select"
              type="button"
              aria-pressed={a?.id === s.alert.id}
              onClick={() => setSelected(s.alert.id)}
            >
              <span className="mono muted">
                {s.alert.id} · {s.alert.asset}
              </span>

              <strong>{s.alert.title}</strong>

              <span
                className="badge"
                data-tone={s.alert.severity.toLowerCase()}
              >
                {s.alert.severity}
              </span>
            </button>
          ))}

          {!visible.length && (
            <p className="muted">No matching observations.</p>
          )}
        </div>
      </section>
    </>
  );
}
