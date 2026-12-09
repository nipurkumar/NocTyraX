import type { EventCategory, Severity, TelemetryEvent } from "./soc";

export const SEVERITIES = ["critical", "high", "medium", "low", "info"] as const;
export const CATEGORIES = ["authentication", "network", "endpoint", "application", "system"] as const;
export const PAGE_SIZE = 50;

export type EventFilters = { query: string; severity: Severity | ""; category: EventCategory | "" };

export function filterEvents(events: readonly TelemetryEvent[], filters: EventFilters) {
  const query = filters.query.trim().toLowerCase();
  return events.filter(event =>
    (!filters.severity || event.severity === filters.severity) &&
    (!filters.category || event.category === filters.category) &&
    (!query || event.source.toLowerCase().includes(query) ||
      event.id.toLowerCase().includes(query) || event.category.includes(query))
  );
}

// Received-time buckets from the supplied page only, not organization-wide totals.
// A fixed snapshot time makes the chart deterministic and avoids hydration differences.
export function receivedBuckets(events: readonly TelemetryEvent[], snapshot: number) {
  const width = 2 * 60 * 60 * 1000;
  const start = snapshot - 12 * width;
  const buckets = Array.from({ length: 12 }, (_, i) => ({
    start: start + i * width, end: start + (i + 1) * width, count: 0,
  }));
  for (const event of events) {
    const time = Date.parse(event.received_at);
    if (!Number.isFinite(time) || time < start || time > snapshot) continue;
    buckets[Math.min(11, Math.floor((time - start) / width))].count++;
  }
  return buckets;
}

// Bounded topology of reported metadata, never inferred asset or attack relationships.
export function sourceTopology(events: readonly TelemetryEvent[]) {
  const sources = new Map<string, number>();
  for (const event of events) sources.set(event.source, (sources.get(event.source) ?? 0) + 1);
  const top = [...sources].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])).slice(0, 6);
  const selected = new Set(top.map(([name]) => name));
  const edges = new Map<string, Map<EventCategory, number>>();
  for (const event of events) {
    if (!selected.has(event.source)) continue;
    const counts = edges.get(event.source) ?? new Map<EventCategory, number>();
    counts.set(event.category, (counts.get(event.category) ?? 0) + 1);
    edges.set(event.source, counts);
  }
  const links = top.flatMap(([source]) => CATEGORIES.flatMap(category => {
    const count = edges.get(source)?.get(category) ?? 0;
    return count ? [{ source, category, count }] : [];
  }));
  return {
    sources: top.map(([name, count]) => ({ name, count })),
    categories: CATEGORIES.filter(category => links.some(link => link.category === category)),
    links,
    omitted: sources.size - top.length,
  };
}
