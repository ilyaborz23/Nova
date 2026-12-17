import { useEffect, useRef, useState } from "react";
import { METRICS } from "./metrics";

// "2026-12-07" -> a local Date (not UTC midnight, which can show the day before)
function parseDay(day) {
  const [y, m, d] = day.split("-").map(Number);
  return new Date(y, m - 1, d);
}

function formatDay(day, withWeekday = false) {
  return parseDay(day).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    ...(withWeekday ? { weekday: "short" } : {}),
  });
}

// A round top for the axis: 0 … max in 4 steps of 1/2/5 × 10^k
function niceScale(max) {
  if (max <= 4) return { top: 4, step: 1 };
  const raw = max / 4;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= raw);
  return { top: Math.ceil(max / step) * step, step };
}

function useWidth() {
  const ref = useRef(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    // Measure on mount as well as on subsequent resizes.
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width));
    const element = ref.current;
    observer.observe(element);
    const initial = requestAnimationFrame(() => setWidth(element.clientWidth));
    return () => {
      cancelAnimationFrame(initial);
      observer.disconnect();
    };
  }, []);
  return [ref, width];
}

// A column with a 4px round top and a square base; a zero draws nothing
function columnPath(x, y, w, h) {
  if (h <= 0) return "";
  const r = Math.min(4, h, w / 2);
  const base = y + h;
  return `M${x},${base}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${base}Z`;
}

const HEIGHT = 220;
const PAD = { top: 22, right: 8, bottom: 26, left: 36 };

// Daily counts as columns, one series. Hover / arrow keys show a day; "Table" shows every value.
export function ColumnChart({ days, values, unit }) {
  const [wrapRef, width] = useWidth();
  const [active, setActive] = useState(null);
  const [asTable, setAsTable] = useState(false);

  const n = values.length;
  const { top, step } = niceScale(Math.max(...values, 0));
  const plotW = Math.max(width - PAD.left - PAD.right, 0);
  const plotH = HEIGHT - PAD.top - PAD.bottom;
  const band = n ? plotW / n : 0;
  const barW = Math.max(Math.min(24, band * 0.7), 2);
  const y = (v) => PAD.top + plotH - (v / top) * plotH;
  const ticks = Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step);
  const labelEvery = Math.ceil(n / 6);
  const maxIndex = values.indexOf(Math.max(...values));
  const total = values.reduce((a, b) => a + b, 0);

  function onKeyDown(e) {
    if (e.key === "ArrowRight") setActive((i) => Math.min((i ?? -1) + 1, n - 1));
    else if (e.key === "ArrowLeft") setActive((i) => Math.max((i ?? n) - 1, 0));
    else if (e.key === "Escape") setActive(null);
    else return;
    e.preventDefault();
  }

  return (
    <div className="column-chart">
      <div className="chart-meta">
        <span><b>{total.toLocaleString()}</b> {unit} in {n} days</span>
        <button className="link-button" onClick={() => setAsTable((t) => !t)}>
          {asTable ? "Chart" : "Table"}
        </button>
      </div>

      {asTable ? (
        <div className="chart-table">
          <table>
            <thead><tr><th>Day</th><th className="num">{unit}</th></tr></thead>
            <tbody>
              {days.map((d, i) => (
                <tr key={d}><td>{formatDay(d, true)}</td><td className="num">{values[i]}</td></tr>
              )).reverse()}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="chart-plot" ref={wrapRef}>
          {width > 0 && (
            <svg
              width={width}
              height={HEIGHT}
              tabIndex={0}
              role="img"
              aria-label={`${unit} per day, ${formatDay(days[0])} to ${formatDay(days[n - 1])}: ${total} in total`}
              onKeyDown={onKeyDown}
              onMouseLeave={() => setActive(null)}
              onBlur={() => setActive(null)}
            >
              {ticks.map((t) => (
                <g key={t}>
                  <line className={t === 0 ? "axis" : "grid"} x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} />
                  <text className="tick" x={PAD.left - 8} y={y(t)} dy="0.32em" textAnchor="end">{t.toLocaleString()}</text>
                </g>
              ))}

              {values.map((v, i) => {
                const cx = PAD.left + band * i + band / 2;
                return (
                  <g key={days[i]}>
                    {active === i && (
                      <rect className="band-highlight" x={PAD.left + band * i} y={PAD.top} width={band} height={plotH} rx={4} />
                    )}
                    <path className="column" d={columnPath(cx - barW / 2, y(v), barW, y(0) - y(v))} />
                    {/* The hit target is the whole day, bigger than the column */}
                    <rect x={PAD.left + band * i} y={PAD.top} width={band} height={plotH + PAD.bottom}
                          fill="transparent" onMouseEnter={() => setActive(i)} />
                    {(i % labelEvery === 0 || i === n - 1) && (n - 1 - i >= labelEvery / 2 || i === n - 1) && (
                      <text className="tick" x={cx} y={HEIGHT - 8} textAnchor="middle">{formatDay(days[i])}</text>
                    )}
                    {/* One direct label: the busiest day */}
                    {i === maxIndex && v > 0 && active === null && (
                      <text className="value-label" x={cx} y={y(v) - 6} textAnchor="middle">{v}</text>
                    )}
                  </g>
                );
              })}
            </svg>
          )}

          {active !== null && (
            <div
              className="chart-tooltip"
              style={{
                left: Math.min(Math.max(PAD.left + band * active + band / 2, 70), width - 70),
                top: Math.max(y(values[active]) - 12, 0),
              }}
            >
              <span>{formatDay(days[active], true)}</span>
              <b>{values[active].toLocaleString()} {unit}</b>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

// A tiny trend line for a stat card: the last point is marked
export function Sparkline({ values, width = 96, height = 30 }) {
  const max = Math.max(...values, 1);
  const step = width / Math.max(values.length - 1, 1);
  const pts = values.map((v, i) => [i * step, height - 5 - (v / max) * (height - 10)]);
  const [lx, ly] = pts[pts.length - 1];
  return (
    <svg className="sparkline" viewBox={`-2 0 ${width + 8} ${height}`} width={width + 6} height={height} aria-hidden="true">
      <polyline points={pts.map((p) => p.join(",")).join(" ")} />
      <circle cx={Math.min(lx, width + 1)} cy={ly} r={4} />
    </svg>
  );
}

// The activity chart with a metric switch above it
export function ActivityChart({ activity, metrics = METRICS }) {
  const [metric, setMetric] = useState(metrics[0].key);
  const current = metrics.find((m) => m.key === metric);
  return (
    <div className="card activity">
      <div className="segmented" role="tablist" aria-label="What to show">
        {metrics.map((m) => (
          <button key={m.key} role="tab" aria-selected={m.key === metric}
                  className={m.key === metric ? "on" : ""} onClick={() => setMetric(m.key)}>
            {m.label}
          </button>
        ))}
      </div>
      <ColumnChart days={activity.days} values={activity[metric]} unit={current.unit} />
    </div>
  );
}
