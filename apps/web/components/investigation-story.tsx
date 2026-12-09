
"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { alerts } from "../lib/demo";

const records = alerts
  .filter(a => a.caseId === "INC-021")
  .sort((a, b) => b.time.localeCompare(a.time));

const chapters = [
  {
    number: "01",
    title: "Detect the unseen.",
    label: "Detection",
    description:
      "An unusual service identity sign-in becomes the starting point for an investigation.",
    insight:
      "An anomaly is a reason to investigate, not proof of compromise.",
    href: "/demo/alerts",
    action: "Inspect alert queue",
  },
  {
    number: "02",
    title: "Connect the unknown.",
    label: "Investigation",
    description:
      "Bring identity, endpoint and network observations together around the affected asset.",
    insight:
      "Shared entities provide context. Analysts must establish whether events are causally related.",
    href: "/demo/graph",
    action: "Explore entity graph",
  },
  {
    number: "03",
    title: "Make the decision.",
    label: "Analyst response",
    description:
      "Review supporting observations, document findings and prepare an accountable response.",
    insight:
      "Response decisions remain human-controlled. This demonstration executes no operational actions.",
    href: "/demo/war-room",
    action: "Enter investigation",
  },
] as const;

const bootStages = [
  "Prepare signal visualization",
  "Assemble fictional entity relationships",
  "Present investigation sequence",
];

const positions = [
  { x: 105, y: 95 },
  { x: 495, y: 95 },
  { x: 105, y: 325 },
  { x: 495, y: 325 },
];

export function InvestigationStory() {
  const [active, setActive] = useState(0);
  const [bootStep, setBootStep] = useState(-1);

  const sectionRef = useRef<HTMLElement>(null);
  const chapterRefs = useRef<(HTMLElement | null)[]>([]);

  const chapter = chapters[active];

  const booting =
    bootStep >= 0 && bootStep < bootStages.length;

  /* Scroll-driven chapter selection */

  useEffect(() => {
    let frame: number | null = null;

    function update() {
      frame = null;

      const section = sectionRef.current;
      if (!section) return;

      const bounds = section.getBoundingClientRect();

      if (
        bounds.bottom < 0 ||
        bounds.top > window.innerHeight
      ) {
        return;
      }

      const target = window.innerHeight * 0.52;

      let nearest = 0;
      let distance = Infinity;

      chapterRefs.current.forEach((element, index) => {
        if (!element) return;

        const rect = element.getBoundingClientRect();
        const center = rect.top + rect.height / 2;
        const difference = Math.abs(center - target);

        if (difference < distance) {
          distance = difference;
          nearest = index;
        }
      });

      setActive(nearest);
    }

    function schedule() {
      if (frame === null) {
        frame = requestAnimationFrame(update);
      }
    }

    window.addEventListener("scroll", schedule, {
      passive: true,
    });

    window.addEventListener("resize", schedule);
    schedule();

    return () => {
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);

      if (frame !== null) {
        cancelAnimationFrame(frame);
      }
    };
  }, []);

  /* Optional cinematic initialization */

  useEffect(() => {
    if (!booting) return;

    const timer = window.setTimeout(() => {
      setBootStep(step => step + 1);
    }, 650);

    return () => window.clearTimeout(timer);
  }, [bootStep, booting]);

  function initialize() {
    const reducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)"
    ).matches;

    setBootStep(reducedMotion ? bootStages.length : 0);
  }

  return (
    <section
      ref={sectionRef}
      className="wrap ntx-story"
      id="workflow"
      tabIndex={-1}
      aria-labelledby="ntx-story-title"
    >
      <header className="ntx-story-heading">
        <p className="eyebrow">
          02 / THE INVESTIGATION SEQUENCE
        </p>

        <h2 id="ntx-story-title">
          Every signal
          <br />
          <span>tells a story.</span>
        </h2>

        <p>
          Follow a fictional security investigation from
          initial observation to analyst review.
        </p>
      </header>

      {/* Optional initialization console */}

      <div className="ntx-boot">
        <div className="ntx-boot-header">
          <div>
            <span className="mono ntx-story-kicker">
              NTX / EXPERIENCE CONTROLLER
            </span>

            <h3>Initialize sequence</h3>

            <p>
              Optional visual introduction.
              No backend services are started.
            </p>
          </div>

          <button
            type="button"
            className="button primary"
            onClick={initialize}
            disabled={booting}
          >
            {booting
              ? "Initializing…"
              : bootStep === bootStages.length
                ? "Replay sequence"
                : "Initialize"}
          </button>
        </div>

        <div className="ntx-boot-steps">
          {bootStages.map((stage, index) => {
            const complete = bootStep > index;
            const current = bootStep === index;

            return (
              <div
                key={stage}
                data-state={
                  complete
                    ? "complete"
                    : current
                      ? "active"
                      : "pending"
                }
              >
                <span className="mono">
                  {complete
                    ? "DONE"
                    : current
                      ? "RUNNING"
                      : "STANDBY"}
                </span>

                <strong>{stage}</strong>
              </div>
            );
          })}
        </div>

        <progress
          aria-label="Visual initialization progress"
          max={bootStages.length}
          value={Math.max(0, bootStep)}
        />

        <p className="mono ntx-boot-status" role="status">
          {bootStep === -1
            ? "Awaiting input"
            : booting
              ? bootStages[bootStep]
              : "Visual sequence ready"}
        </p>
      </div>

      <nav
        className="ntx-chapter-nav"
        aria-label="Investigation chapters"
      >
        {chapters.map((item, index) => (
          <a
            key={item.number}
            href={`#ntx-chapter-${index}`}
            aria-current={
              active === index ? "step" : undefined
            }
          >
            <span className="mono">{item.number}</span>
            {item.label}
          </a>
        ))}
      </nav>

      <div className="ntx-story-grid">
        {/* Scroll-reactive visualization */}

        <figure className="ntx-story-visual">
          <div className="ntx-story-visual-header">
            <span className="mono">
              CASE / INC-021
            </span>

            <span className="mono">
              SYNTHETIC
            </span>
          </div>

          <svg
            viewBox="0 0 600 420"
            className="ntx-story-svg"
            aria-hidden="true"
          >
            <defs>
              <pattern
                id="ntx-story-grid-pattern"
                width="24"
                height="24"
                patternUnits="userSpaceOnUse"
              >
                <path
                  d="M24 0H0V24"
                  fill="none"
                  stroke="#d7f467"
                  strokeOpacity=".055"
                />
              </pattern>

              <radialGradient id="ntx-story-halo">
                <stop
                  offset="0"
                  stopColor="#d7f467"
                  stopOpacity=".15"
                />

                <stop
                  offset="1"
                  stopColor="#d7f467"
                  stopOpacity="0"
                />
              </radialGradient>
            </defs>

            <rect
              width="600"
              height="420"
              fill="url(#ntx-story-grid-pattern)"
            />

            <circle
              cx="300"
              cy="210"
              r="170"
              fill="url(#ntx-story-halo)"
            />

            {[78, 108, 142].map(radius => (
              <circle
                key={radius}
                cx="300"
                cy="210"
                r={radius}
                fill="none"
                stroke="#d7f467"
                strokeOpacity=".18"
                strokeDasharray={
                  radius === 108 ? "3 8" : undefined
                }
              />
            ))}

            {records.map((record, index) => {
              const position = positions[index];

              if (!position) return null;

              const highlighted =
                active === 0
                  ? record.severity === "Critical"
                  : active === 1;

              return (
                <g key={record.id}>
                  <path
                    d={`M ${position.x} ${position.y}
                        Q 300 ${position.y} 300 210`}
                    fill="none"
                    stroke="#d7f467"
                    strokeWidth={
                      highlighted ? 1.8 : 1
                    }
                    strokeOpacity={
                      highlighted ? 0.8 : 0.15
                    }
                    strokeDasharray="5 9"
                    className={
                      highlighted
                        ? "ntx-story-signal"
                        : undefined
                    }
                  />

                  <g
                    transform={
                      `translate(${position.x},${position.y})`
                    }
                  >
                    <rect
                      x="-77"
                      y="-32"
                      width="154"
                      height="64"
                      rx="5"
                      fill="#171b14"
                      stroke={
                        highlighted
                          ? "#d7f467"
                          : "#47513b"
                      }
                    />

                    <text
                      y="-12"
                      textAnchor="middle"
                      fill="#d7f467"
                      fontSize="11"
                    >
                      {record.id}
                    </text>

                    <text
                      y="5"
                      textAnchor="middle"
                      fill="#eff4e7"
                      fontSize="12"
                    >
                      {record.source}
                    </text>

                    <text
                      y="20"
                      textAnchor="middle"
                      fill="#b3b8aa"
                      fontSize="10"
                    >
                      {record.time} UTC
                    </text>
                  </g>
                </g>
              );
            })}

            <circle
              cx="300"
              cy="210"
              r="64"
              fill="#20291a"
              stroke="#d7f467"
              strokeWidth={active === 2 ? 2.5 : 1}
            />

            <text
              x="300"
              y="193"
              fill="#d7f467"
              fontSize="10"
              textAnchor="middle"
            >
              {active === 2
                ? "ANALYST REVIEW"
                : "OBSERVED ASSET"}
            </text>

            <text
              x="300"
              y="215"
              fill="#efffc2"
              fontSize="16"
              fontWeight="bold"
              textAnchor="middle"
            >
              LAB-APP-07
            </text>

            <text
              x="300"
              y="233"
              fill="#b3b8aa"
              fontSize="11"
              textAnchor="middle"
            >
              INC-021
            </text>
          </svg>

          <figcaption
            key={active}
            className="ntx-story-caption"
          >
            <span className="mono ntx-story-kicker">
              CHAPTER {chapter.number} / 03
            </span>

            <h3>{chapter.label}</h3>
            <p>{chapter.insight}</p>

            <div className="ntx-story-progress">
              {chapters.map((item, index) => (
                <span
                  key={item.number}
                  data-active={index <= active}
                />
              ))}
            </div>
          </figcaption>
        </figure>

        {/* Narrative chapters */}

        <div className="ntx-story-chapters">
          {chapters.map((item, index) => (
            <article
              key={item.number}
              ref={element => {
                chapterRefs.current[index] = element;
              }}
              id={`ntx-chapter-${index}`}
              tabIndex={-1}
              className="ntx-story-chapter"
              data-active={active === index}
            >
              <span className="ntx-chapter-number">
                {item.number}
              </span>

              <p className="eyebrow">{item.label}</p>

              <h3>{item.title}</h3>

              <p>{item.description}</p>

              {index === 0 && records[0] && (
                <div className="ntx-story-record">
                  <span className="mono">
                    {records[0].id} · {records[0].severity}
                  </span>

                  <strong>{records[0].title}</strong>
                </div>
              )}

              {index === 1 && (
                <div className="ntx-story-record">
                  <span className="mono">
                    CORRELATION CONTEXT
                  </span>

                  <strong>
                    {records.length} observations
                  </strong>

                  <span>
                    {new Set(records.map(a => a.source)).size}
                    {" distinct sources"}
                  </span>
                </div>
              )}

              {index === 2 && (
                <div className="ntx-story-record">
                  <span className="mono">
                    HUMAN-CONTROLLED RESPONSE
                  </span>

                  <strong>
                    Evidence before assumptions
                  </strong>
                </div>
              )}

              <Link className="text-link" href={item.href}>
                {item.action} ↗
              </Link>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
