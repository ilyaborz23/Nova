import { useEffect, useState } from "react";
import { adminService } from "../../services/adminService";
import { getErrorMessage } from "../../services/api";

const fields = ["calls", "inputs", "cached", "outputs", "thinking", "usd", "unpriced"];

function total(rows) {
  const result = Object.fromEntries(fields.map((key) => [key, 0]));
  for (const row of rows) {
    // MySQL decimal sums can arrive as strings.
    for (const key of fields) result[key] += Number(row[key] ?? 0);
  }
  return result;
}

function money(value, currency) {
  return new Intl.NumberFormat("en-IL", {
    style: "currency", currency, maximumFractionDigits: 7,
  }).format(value);
}

function cost(row, rate) {
  if (!row.calls || Number(row.calls) === Number(row.unpriced)) return "—";
  const amount = rate ? money(row.usd * rate, "ILS") : money(row.usd, "USD");
  return Number(row.unpriced) ? amount + " (partial)" : amount;
}

function UsageTable({ title, label, rows, rate }) {
  return (
    <div className="card report">
      <h2>{title}</h2>
      <div className="table-scroll">
        <table>
          <thead>
            <tr><th>{label}</th><th>Calls</th><th>Input</th><th>Cached</th><th>Output</th>
              <th>Thinking</th><th>Unpriced</th><th>Est. cost</th></tr>
          </thead>
          <tbody>
            {rows.map((row, index) => (
              <tr key={index}>
                <td>{row.label}</td>
                {fields.filter((key) => key !== "usd").map((key) => (
                  <td key={key}>{row[key] == null ? "—" : Number(row[key]).toLocaleString()}</td>
                ))}
                <td>{cost(row, rate)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {!rows.length && <p>No calls recorded for this period.</p>}
      </div>
    </div>
  );
}

function Pricing({ prices }) {
  return (
    <div className="card report">
      <h2>Gemini pricing</h2>
      <p>Standard USD per million tokens. Rates are set on the server when each call is recorded.</p>
      <div className="table-scroll">
        <table>
          <thead><tr><th>Model</th><th>Input</th><th>Cached input</th><th>Output</th></tr></thead>
          <tbody>
            {Object.entries(prices).map(([model, rates]) => (
              <tr key={model}><td>{model}</td>{rates.map((r, i) => <td key={i}>{r}</td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Margin({ businesses, byId, rate, onOpen }) {
  return (
    <div className="card report">
      <h2>Monthly plan less Gemini costs</h2>
      <p className="muted">Last 30 UTC days of recorded calls. Excludes other expenses.
        A dash means missing usage, pricing or exchange rate.</p>
      <div className="table-scroll">
        <table>
          <thead><tr><th>Business</th><th>Plan</th><th>Est. AI cost</th><th>Plan less AI</th></tr></thead>
          <tbody>
            {businesses.map((b) => {
              const price = b.is_active && !b.trial && !b.is_free ? Number(b.price) : 0;
              const usage = total(byId.get(b.id) ?? []);
              const complete = usage.calls && !usage.unpriced && rate;
              return (
                <tr key={b.id}>
                  <td><button className="name-button" onClick={() => onOpen(b.id)}>{b.name}</button></td>
                  <td>{money(price, "ILS")}</td><td>{cost(usage, rate)}</td>
                  <td>{complete ? money(price - usage.usd * rate, "ILS") : "—"}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function AiUsage({ page, businesses, onOpen }) {
  const [days, setDays] = useState(30);
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    adminService.getAiUsage(days, controller.signal)
      .then(setReport)
      .catch((err) => {
        if (!controller.signal.aborted) setError(getErrorMessage(err));
      });
    return () => controller.abort();
  }, [days]);

  if (error) return <p className="error">{error}</p>;
  if (!report || (!report.missing_table && report.days !== days)) return <p>Loading usage…</p>;
  if (report.missing_table) return <p className="error">Apply Database/migrations/022_ai_usage.sql to start tracking.</p>;
  if (page === "Settings") return <Pricing prices={report.prices} />;

  const { rows, answers, rate } = report;
  const byId = new Map();
  const names = new Map(businesses.map((b) => [b.id, b.name]));
  for (const row of rows) {
    if (!byId.has(row.business_id)) byId.set(row.business_id, []);
    byId.get(row.business_id).push(row);
  }
  if (page === "Revenue") return <Margin {...{ businesses, byId, rate, onOpen }} />;

  const summary = total(rows);
  const name = (id) => id == null ? "Public previews" : names.get(id) ?? "Platform account";
  const groups = Array.from(byId, ([id, items]) => ({
    ...total(items),
    label: names.has(id)
      ? <button className="name-button" onClick={() => onOpen(id)}>{name(id)}</button>
      : name(id),
  }));
  return (
    <>
      <div className="card report">
        <div className="admin-toolbar">
          <h2>Estimated Gemini cost · {cost(summary, rate)}</h2>
          <select aria-label="Reporting period" value={days} onChange={(e) => setDays(Number(e.target.value))}>
            <option value={1}>Today · UTC</option>
            <option value={30}>Last 30 days · UTC</option>
          </select>
        </div>
        <p>{summary.calls} calls · {summary.unpriced} unpriced · {money(summary.usd, "USD")} priced usage
          {rate ? " · 1 USD = " + rate + " ILS" : ""}</p>
        <p className="muted">Paid list prices since tracking began. Cached tokens are included in input.
          Missing token counts or prices are excluded. Credits, free tiers and extra fees are not applied.</p>
      </div>
      <UsageTable title="Usage by business" label="Business" rows={groups} rate={rate} />
      <UsageTable title="Operations" label="Business · operation · model" rate={rate}
        rows={rows.map((r) => ({ ...r, label: [name(r.business_id), r.operation, r.model].join(" · ") }))} />
      <UsageTable title="Latest 50 chat responses" label="Business · UTC" rate={rate}
        rows={answers.map((r) => ({ ...r, label: name(r.business_id) + " · " + r.time_utc.slice(0, 19).replace("T", " ") }))} />
    </>
  );
}
