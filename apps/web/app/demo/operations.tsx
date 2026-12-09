
"use client";

import Link from "next/link";
import { useState, type ReactNode } from "react";
import {
  alerts,
  cases,
  caseProgress,
  type DemoAlert,
  type DemoView,
  type ReviewState,
} from "../../lib/demo";
import { ThreatMap } from "./threat-map";

function Panel({
  title,
  tag,
  children,
}: {
  title: string;
  tag?: string;
  children: ReactNode;
}) {
  return (
    <section className="demo-panel studio-panel">
      <div className="panel-title">
        <h2>{title}</h2>
        {tag && <span className="mono muted">{tag}</span>}
      </div>

      <div className="panel-content studio-content">
        {children}
      </div>
    </section>
  );
}

function Notice({ children }: { children: ReactNode }) {
  return (
    <div className="module-banner">
      <span className="mono">SYNTHETIC OPERATIONS</span>
      <p>{children}</p>
    </div>
  );
}

function Badge({ alert }: { alert: DemoAlert }) {
  return (
    <span
      className="badge"
      data-tone={alert.severity.toLowerCase()}
    >
      {alert.severity}
    </span>
  );
}

function Observation({
  alert,
  reviewed,
  onInspect,
}: {
  alert: DemoAlert;
  reviewed: ReviewState;
  onInspect: (id: string) => void;
}) {
  return (
    <Link
      className="module-linked"
      href="/demo/alerts"
      onClick={() => onInspect(alert.id)}
    >
      <span className="mono muted">
        {alert.id} · {alert.time} UTC
      </span>

      <strong>{alert.title}</strong>

      <div className="studio-actions">
        <Badge alert={alert} />
        <span className="muted">
          {reviewed[alert.id] ? "Reviewed" : "Unreviewed"}
        </span>
      </div>

      <span className="mono muted">
        {alert.asset} · {alert.source}
      </span>
    </Link>
  );
}

/* =========================================================
   CORRELATION ENGINE
========================================================= */

type Correlation = {
  id: string;
  first: DemoAlert;
  second: DemoAlert;
  reasons: string[];
  minutes: number;
  score: number;
};

function seconds(time: string) {
  const [h, m, s] = time.split(":").map(Number);
  return h * 3600 + m * 60 + s;
}

function correlate(
  records: readonly DemoAlert[],
  windowMinutes: number,
  minimumScore: number
): Correlation[] {
  const results: Correlation[] = [];

  for (let i = 0; i < records.length; i++) {
    for (let j = i + 1; j < records.length; j++) {
      const a = records[i];
      const b = records[j];

      const minutes =
        Math.abs(seconds(a.time) - seconds(b.time)) / 60;

      if (minutes > windowMinutes) continue;

      const reasons: string[] = [];
      let score = 0;

      if (a.asset === b.asset) {
        reasons.push(`Shared asset: ${a.asset}`);
        score += 35;
      }

      if (a.actor === b.actor) {
        reasons.push(`Shared identity: ${a.actor}`);
        score += 30;
      }

      if (a.indicator === b.indicator) {
        reasons.push(`Shared indicator: ${a.indicator}`);
        score += 35;
      }

      // Time proximity alone is not enough.
      if (!reasons.length) continue;

      if (minutes <= 15) {
        reasons.push("Observed within 15 minutes");
        score += 15;
      }

      if (a.source !== b.source) {
        reasons.push("Different observation sources");
        score += 10;
      }

      score = Math.min(score, 100);

      if (score < minimumScore) continue;

      const [first, second] =
        a.time <= b.time ? [a, b] : [b, a];

      results.push({
        id: `${first.id}:${second.id}`,
        first,
        second,
        reasons,
        minutes,
        score,
      });
    }
  }

  return results.sort(
    (a, b) => b.score - a.score || a.minutes - b.minutes
  );
}

function CorrelationEngine({
  reviewed,
  onInspect,
}: {
  reviewed: ReviewState;
  onInspect: (id: string) => void;
}) {
  const [caseId, setCaseId] = useState("");
  const [windowMinutes, setWindowMinutes] = useState(30);
  const [minimumScore, setMinimumScore] = useState(35);
  const [selected, setSelected] = useState("");

  const records = alerts.filter(
    a => !caseId || a.caseId === caseId
  );

  const matches = correlate(
    records,
    windowMinutes,
    minimumScore
  );

  const active =
    matches.find(m => m.id === selected) ?? matches[0];

  const linked = new Set(
    matches.flatMap(m => [m.first.id, m.second.id])
  ).size;

  return (
    <>
      <Notice>
        Rule-based correlation across fictional observations.
        Scores measure association strength, not probability
        of compromise or verified causation.
      </Notice>

      <div className="module-kpis">
        <div>
          <span>Correlation matches</span>
          <strong>{matches.length}</strong>
        </div>

        <div>
          <span>Linked observations</span>
          <strong>{linked}</strong>
        </div>

        <div>
          <span>Highest association</span>
          <strong>{matches[0]?.score ?? 0}/100</strong>
        </div>
      </div>

      <Panel title="Correlation configuration" tag="RULE BASED">
        <div className="hunt-fields">
          <label>
            Investigation scope
            <select
              className="field"
              value={caseId}
              onChange={e => setCaseId(e.target.value)}
            >
              <option value="">All observations</option>
              {cases.map(c => (
                <option key={c.id} value={c.id}>
                  {c.id}
                </option>
              ))}
            </select>
          </label>

          <label>
            Time window: {windowMinutes} minutes
            <input
              type="range"
              min={5}
              max={120}
              step={5}
              value={windowMinutes}
              onChange={e =>
                setWindowMinutes(Number(e.target.value))
              }
            />
          </label>

          <label>
            Minimum association: {minimumScore}
            <input
              type="range"
              min={0}
              max={100}
              step={5}
              value={minimumScore}
              onChange={e =>
                setMinimumScore(Number(e.target.value))
              }
            />
          </label>
        </div>
      </Panel>

      <div className="studio-grid">
        <Panel
          title="Correlation results"
          tag={`${matches.length} MATCHES`}
        >
          <div className="studio-records">
            {matches.map(match => (
              <button
                key={match.id}
                type="button"
                className="studio-select"
                aria-pressed={active?.id === match.id}
                onClick={() => setSelected(match.id)}
              >
                <span className="mono muted">
                  {match.first.id} → {match.second.id}
                </span>

                <strong>
                  {match.first.asset} / {match.second.asset}
                </strong>

                <span>
                  Association score: {match.score}/100
                </span>

                <progress
                  aria-label="Association score"
                  value={match.score}
                  max={100}
                />

                <small>
                  {match.minutes.toFixed(1)} minutes apart
                </small>
              </button>
            ))}

            {!matches.length && (
              <p className="muted">
                No matching associations. Adjust the filters.
              </p>
            )}
          </div>
        </Panel>

        <Panel title="Correlation inspector" tag="EXPLAINABLE">
          {active ? (
            <>
              <div className="studio-summary">
                <span className="mono muted">
                  ASSOCIATION SCORE
                </span>
                <h3>{active.score}/100</h3>
              </div>

              <Observation
                alert={active.first}
                reviewed={reviewed}
                onInspect={onInspect}
              />

              <div className="studio-trace">
                {active.reasons.map(reason => (
                  <div className="module-linked" key={reason}>
                    <span>{reason}</span>
                  </div>
                ))}
              </div>

              <Observation
                alert={active.second}
                reviewed={reviewed}
                onInspect={onInspect}
              />

              <Link
                className="button"
                href="/demo/graph"
              >
                Explore investigation graph ↗
              </Link>
            </>
          ) : (
            <p className="muted">No correlation selected.</p>
          )}
        </Panel>
      </div>
    </>
  );
}

/* =========================================================
   INVESTIGATION PRIORITY SCORING
========================================================= */

const severityWeights = {
  Critical: 65,
  High: 45,
  Medium: 25,
  Low: 10,
} as const;

function calculatePriority(
  records: readonly DemoAlert[],
  reviewed: ReviewState
) {
  const open = records.filter(a => !reviewed[a.id]);

  const severity = Math.max(
    0,
    ...open.map(a => severityWeights[a.severity])
  );

  const volume = Math.min(
    Math.max(open.length - 1, 0) * 5,
    20
  );

  const sources = new Set(open.map(a => a.source)).size;

  const diversity = Math.min(
    Math.max(sources - 1, 0) * 5,
    15
  );

  const score = Math.min(
    severity + volume + diversity,
    100
  );

  const level =
    score >= 80 ? "Critical" :
      score >= 60 ? "High" :
        score >= 30 ? "Medium" :
          score > 0 ? "Low" :
            "Reviewed";

  return {
    score,
    level,
    severity,
    volume,
    diversity,
    open,
    sources,
  };
}

function RiskScoring({
  reviewed,
  onInspect,
}: {
  reviewed: ReviewState;
  onInspect: (id: string) => void;
}) {
  const [scope, setScope] = useState<"asset" | "case">("asset");
  const [selected, setSelected] = useState("");

  const groups = [...new Set(
    alerts.map(a => scope === "asset" ? a.asset : a.caseId)
  )].map(id => {
    const records = alerts.filter(
      a => (scope === "asset" ? a.asset : a.caseId) === id
    );

    return {
      id,
      records,
      ...calculatePriority(records, reviewed),
    };
  }).sort((a, b) => b.score - a.score);

  const active =
    groups.find(g => g.id === selected) ?? groups[0];

  const average = groups.length
    ? Math.round(
      groups.reduce((sum, g) => sum + g.score, 0) /
      groups.length
    )
    : 0;

  return (
    <>
      <Notice>
        Transparent investigation-priority scoring.
        Reviewing an observation reduces pending workload,
        but does not establish that an underlying threat
        has been resolved.
      </Notice>

      <div className="module-kpis">
        <div>
          <span>Highest priority</span>
          <strong>{groups[0]?.score ?? 0}/100</strong>
        </div>

        <div>
          <span>Average priority</span>
          <strong>{average}</strong>
        </div>

        <div>
          <span>High or critical groups</span>
          <strong>
            {groups.filter(g => g.score >= 60).length}
          </strong>
        </div>
      </div>

      <div className="workspace-filters">
        <label>
          Group by
          <select
            className="field"
            value={scope}
            onChange={e => {
              setScope(e.target.value === "case" ? "case" : "asset");
              setSelected("");
            }}
          >
            <option value="asset">Asset</option>
            <option value="case">Incident</option>
          </select>
        </label>
      </div>

      <div className="studio-grid">
        <Panel title="Priority ranking" tag="DYNAMIC">
          <div className="studio-records">
            {groups.map(group => (
              <button
                type="button"
                key={group.id}
                className="studio-select"
                aria-pressed={active?.id === group.id}
                onClick={() => setSelected(group.id)}
              >
                <div className="studio-actions">
                  <strong>{group.id}</strong>

                  <span
                    className="badge"
                    data-tone={
                      group.level === "Reviewed"
                        ? "success"
                        : group.level.toLowerCase()
                    }
                  >
                    {group.level}
                  </span>
                </div>

                <strong>{group.score}/100</strong>

                <progress
                  aria-label={`${group.id} priority`}
                  max={100}
                  value={group.score}
                />

                <small>
                  {group.open.length} unreviewed observations
                </small>
              </button>
            ))}
          </div>
        </Panel>

        <Panel title="Score breakdown" tag="NO BLACK BOX">
          {active && (
            <>
              <div className="studio-summary">
                <span className="mono muted">{active.id}</span>
                <h3>{active.score}/100</h3>
              </div>

              {[
                ["Severity", active.severity, 65],
                ["Alert volume", active.volume, 20],
                ["Source diversity", active.diversity, 15],
              ].map(([label, value, max]) => (
                <div className="studio-records" key={label}>
                  <div className="studio-actions">
                    <strong>{label}</strong>
                    <span className="mono muted">
                      +{value}/{max}
                    </span>
                  </div>

                  <progress
                    aria-label={String(label)}
                    value={Number(value)}
                    max={Number(max)}
                  />
                </div>
              ))}

              <p className="muted">
                Score = highest unreviewed severity weight
                + volume bonus + source diversity bonus.
              </p>

              <h3>Pending observations</h3>

              {active.open.map(alert => (
                <Observation
                  key={alert.id}
                  alert={alert}
                  reviewed={reviewed}
                  onInspect={onInspect}
                />
              ))}

              {!active.open.length && (
                <p>No pending observations in this group.</p>
              )}
            </>
          )}
        </Panel>
      </div>
    </>
  );
}

/* =========================================================
   INCIDENT WAR ROOM
========================================================= */

type AnalystNote = {
  id: number;
  text: string;
  time: string;
};

type CaseTask = {
  id: string;
  title: string;
  done: boolean;
};

type WarRoomState = {
  notes: AnalystNote[];
  tasks: CaseTask[];
  status: string;
};

function initialRoom(): WarRoomState {
  return {
    notes: [],
    status: "Investigating",
    tasks: [
      {
        id: "scope",
        title: "Establish affected assets and identities",
        done: false,
      },
      {
        id: "timeline",
        title: "Review the observation timeline",
        done: false,
      },
      {
        id: "evidence",
        title: "Inspect supporting evidence",
        done: false,
      },
      {
        id: "hypothesis",
        title: "Document investigation hypotheses",
        done: false,
      },
      {
        id: "response",
        title: "Document proposed response actions",
        done: false,
      },
    ],
  };
}

function IncidentWarRoom({
  reviewed,
  onInspect,
}: {
  reviewed: ReviewState;
  onInspect: (id: string) => void;
}) {
  const [caseId, setCaseId] = useState<string>(cases[0].id);
  const [draft, setDraft] = useState("");
  const [rooms, setRooms] = useState<
    Record<string, WarRoomState>
  >(() =>
    Object.fromEntries(
      cases.map(c => [c.id, initialRoom()])
    )
  );

  const currentCase = cases.find(c => c.id === caseId)!;
  const room = rooms[caseId];
  const records = alerts.filter(a => a.caseId === caseId);
  const progress = caseProgress(caseId, reviewed);
  const priority = calculatePriority(records, reviewed);
  const completed = room.tasks.filter(t => t.done).length;

  function updateRoom(
    update: (previous: WarRoomState) => WarRoomState
  ) {
    setRooms(previous => ({
      ...previous,
      [caseId]: update(previous[caseId]),
    }));
  }

  function addNote() {
    const text = draft.trim().slice(0, 2000);
    if (!text) return;

    const time = new Date().toISOString();

    updateRoom(previous => ({
      ...previous,
      notes: [
        ...previous.notes,
        {
          id: (previous.notes.at(-1)?.id ?? 0) + 1,
          text,
          time,
        },
      ],
    }));

    setDraft("");
  }

  function exportCase() {
    const payload = {
      dataset: "SYNTHETIC",
      disclaimer: "Not operational evidence or incident closure",
      case: currentCase,
      investigationStatus: room.status,
      reviewProgress: progress,
      priority: priority.score,
      tasks: room.tasks,
      notes: room.notes,
      observations: records.map(a => ({
        ...a,
        reviewed: Boolean(reviewed[a.id]),
      })),
    };

    const url = URL.createObjectURL(
      new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json",
      })
    );

    const link = document.createElement("a");
    link.href = url;
    link.download = `noctyrax-synthetic-${caseId}.json`;
    link.click();

    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  return (
    <>
      <Notice>
        Local investigation workspace. Notes and task
        decisions are temporary and reset when leaving
        this page or refreshing. Use fictional information
        only. No operational response actions are executed.
      </Notice>

      <div className="workspace-filters">
        <label>
          Active investigation
          <select
            className="field"
            value={caseId}
            onChange={e => {
              setCaseId(e.target.value);
              setDraft("");
            }}
          >
            {cases.map(c => (
              <option key={c.id} value={c.id}>
                {c.id} — {c.title}
              </option>
            ))}
          </select>
        </label>

        <button
          className="button"
          type="button"
          onClick={exportCase}
        >
          Export case snapshot
        </button>
      </div>

      <div className="module-kpis">
        <div>
          <span>Investigation priority</span>
          <strong>{priority.score}/100</strong>
        </div>

        <div>
          <span>Reviewed observations</span>
          <strong>{progress.done}/{progress.total}</strong>
        </div>

        <div>
          <span>Completed tasks</span>
          <strong>{completed}/{room.tasks.length}</strong>
        </div>
      </div>

      <div className="studio-grid">
        <div>
          <Panel title={currentCase.title} tag={caseId}>
            <p className="muted">
              Assigned analyst: {currentCase.owner}
            </p>

            <label>
              Investigation status
              <select
                className="field"
                value={room.status}
                onChange={e => {
                  const status = e.target.value;
                  updateRoom(previous => ({
                    ...previous,
                    status,
                  }));
                }}
              >
                <option>Investigating</option>
                <option>Awaiting evidence</option>
                <option>Awaiting review</option>
                <option>Review documented</option>
              </select>
            </label>

            <div className="studio-actions">
              <Link className="button" href="/demo/timeline">
                Timeline
              </Link>

              <Link className="button" href="/demo/graph">
                Entity graph
              </Link>

              <Link className="button" href="/demo/evidence">
                Evidence vault
              </Link>
            </div>
          </Panel>

          <Panel title="Analyst journal" tag="SESSION ONLY">
            <label>
              Add investigation note
              <textarea
                className="field studio-editor"
                style={{ minHeight: "100px" }}
                value={draft}
                maxLength={2000}
                onChange={e => setDraft(e.target.value)}
                placeholder="Record a fictional finding, hypothesis or next step..."
              />
            </label>

            <button
              type="button"
              className="button primary"
              disabled={!draft.trim()}
              onClick={addNote}
            >
              Add note
            </button>

            <div className="studio-trace">
              {[...room.notes].reverse().map(note => (
                <article
                  className="module-linked"
                  key={note.id}
                >
                  <span className="mono muted">
                    NOTE {note.id} · {note.time}
                  </span>

                  <p style={{ whiteSpace: "pre-wrap" }}>
                    {note.text}
                  </p>
                </article>
              ))}

              {!room.notes.length && (
                <p className="muted">
                  No investigation notes recorded.
                </p>
              )}
            </div>
          </Panel>
        </div>

        <div>
          <Panel title="Investigation checklist" tag="LOCAL">
            <progress
              aria-label="Investigation task progress"
              max={room.tasks.length}
              value={completed}
            />

            {room.tasks.map(task => (
              <label className="studio-check" key={task.id}>
                <input
                  type="checkbox"
                  checked={task.done}
                  onChange={() =>
                    updateRoom(previous => ({
                      ...previous,
                      tasks: previous.tasks.map(t =>
                        t.id === task.id
                          ? { ...t, done: !t.done }
                          : t
                      ),
                    }))
                  }
                />

                <span
                  style={{
                    textDecoration: task.done
                      ? "line-through"
                      : "none",
                  }}
                >
                  {task.title}
                </span>
              </label>
            ))}
          </Panel>

          <Panel
            title="Associated observations"
            tag={`${records.length} RECORDS`}
          >
            {records.map(alert => (
              <Observation
                key={alert.id}
                alert={alert}
                reviewed={reviewed}
                onInspect={onInspect}
              />
            ))}
          </Panel>
        </div>
      </div>
    </>
  );
}


export function OperationsModule({
  view,
  reviewed,
  onInspect,
}: {
  view: DemoView;
  reviewed: ReviewState;
  onInspect: (id: string) => void;
}) {
  switch (view) {
    case "correlation":
      return (
        <CorrelationEngine
          reviewed={reviewed}
          onInspect={onInspect}
        />
      );

    case "risk":
      return (
        <RiskScoring
          reviewed={reviewed}
          onInspect={onInspect}
        />
      );

    case "war-room":
      return (
        <IncidentWarRoom
          reviewed={reviewed}
          onInspect={onInspect}
        />
      );
    case "threat-map":
      return (
        <ThreatMap
          reviewed={reviewed}
          onInspect={onInspect}
        />
      );

    default:
      return null;
  }
}
