import { ActivityChart } from "./charts";
import { METRICS } from "./metrics";

// SVG paths share a 24px grid. Keep the navigation independent of external icon libraries.
const icons = {
  Overview: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  Businesses: "M4 21V3h12v18 M16 10h4v11 M2 21h20 M8 7h4 M8 11h4 M8 15h4",
  Revenue: "M2 5h20v14H2z M2 10h20 M6 15h4",
  Analytics: "M4 20V10 M12 20V4 M20 20v-7",
  Conversations: "M3 4h18v13H9l-6 4z M8 9h8 M8 13h5",
  "AI Usage": "M10 3Q10 12 2 13Q10 14 10 22Q11 14 19 13Q11 12 10 3 M19 2v6 M16 5h6",
  Integrations: "M8 3v5 M16 3v5 M5 8h14v3a7 7 0 0 1-14 0z M12 18v4",
  Settings: "M3 7h5 M12 7h9 M3 17h10 M17 17h4 M8 5h4v4H8z M13 15h4v4h-4z",
};

export function AdminNav({ page, onChange }) {
  return (
    <nav className="admin-nav" aria-label="Nova admin">
      {Object.entries(icons).map(([name, path]) => (
        <button key={name} aria-current={page === name ? "page" : undefined}
                onClick={() => onChange(name)}>
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
               strokeWidth="1.7" strokeLinejoin="round" strokeLinecap="round" aria-hidden="true">
            <path d={path} />
          </svg>
          {name}
        </button>
      ))}
    </nav>
  );
}

const money = new Intl.NumberFormat("en-IL", { style: "currency", currency: "ILS" });
const chatMetrics = METRICS.filter((m) => ["conversations", "messages"].includes(m.key));

function CostSetting({ cost, onCost }) {
  function change(event) {
    const value = event.target.value;
    if (Number(value) < 0 || !Number.isFinite(Number(value))) return;
    localStorage.setItem("nova-cost-per-1000", value);
    onCost(value);
  }
  return (
    <div className="card report">
      <h2>Gemini cost estimate</h2>
      <label>Estimated cost per 1,000 customer messages (₪)
        <input type="number" min="0" step="any" placeholder="Enter rate" value={cost} onChange={change} />
      </label>
      <p className="muted">Divide your Gemini bill in shekels by customer messages for the same period,
        then multiply by 1,000. Saved in this browser only. Clear the field to disable estimates.</p>
    </div>
  );
}

function ReportTable({ headings, rows, onOpen }) {
  return (
    <div className="table-scroll">
      <table>
        <thead><tr><th>Business</th>{headings.map((h) => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>
          {rows.map(({ business, cells, key }) => (
            <tr key={key ?? business.id}>
              <td><button className="name-button" onClick={() => onOpen(business.id)}>{business.name}</button></td>
              {cells.map((cell, i) => <td key={headings[i]}>{cell}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
      {!rows.length && <p className="muted">No records yet.</p>}
    </div>
  );
}

export function Reports({ page, businesses, stats, activity, cost, onCost, onOpen }) {
  if (page === "Settings") return <CostSetting cost={cost} onCost={onCost} />;

  if (page === "Analytics") {
    const converted = stats.converted_chats;
    const rate = stats.conversations && converted != null
      ? (100 * converted / stats.conversations).toFixed(1) + "%" : "—";
    return (
      <>
        <div className="card report">
          <h2>Chat to lead · {rate}</h2>
          <p>{converted ?? "—"} of {stats.conversations} stored chats generated at least one lead.</p>
          <p className="muted">Visitor counts and trial-to-payment conversion require visitor and payment history.</p>
        </div>
        <ActivityChart activity={activity} />
      </>
    );
  }

  if (page === "Conversations") {
    const rows = [...businesses].sort((a, b) => b.conversations - a.conversations)
      .map((b) => ({ business: b, cells: [b.conversations, b.customer_messages, b.leads, b.bookings] }));
    return (
      <>
        <ActivityChart activity={activity} metrics={chatMetrics} />
        <ReportTable headings={["Chats", "Customer messages", "Leads", "Bookings"]} rows={rows} onOpen={onOpen} />
      </>
    );
  }

  if (page === "Integrations") {
    const byId = new Map(businesses.map((b) => [b.id, b]));
    const rows = (stats.connections ?? []).filter((c) => byId.has(c.business_id)).map((c) => ({
      key: c.business_id + ":" + c.provider,
      business: byId.get(c.business_id),
      cells: [c.provider.replaceAll("_", " "), c.failed ? "Error recorded" : "No recorded error"],
    }));
    return (
      <div className="card report">
        <h2>Connected services</h2>
        <p className="muted">Last recorded status. Refresh to check for newly reported errors.</p>
        <ReportTable headings={["Service", "Status"]} rows={rows} onOpen={onOpen} />
      </div>
    );
  }

  if (page !== "Revenue" && page !== "AI Usage") return null;
  const revenue = page === "Revenue";
  const rows = businesses.map((b) => {
    const price = b.is_active && !b.trial && !b.is_free ? b.price : 0;
    const estimate = cost !== "" && b.messages_30d != null ? b.messages_30d * Number(cost) / 1000 : null;
    const cells = [b.messages_30d ?? "—", estimate === null ? "—" : money.format(estimate)];
    if (revenue) cells.push(money.format(price), estimate === null ? "—" : money.format(price - estimate));
    return { business: b, cells };
  });
  const headings = ["Messages · 30 days", "Est. Gemini cost"];
  if (revenue) headings.push("Monthly plan", "Plan less est. AI");
  return (
    <>
      {!revenue && <CostSetting cost={cost} onCost={onCost} />}
      <div className="card report">
        <h2>{revenue ? "Monthly plan estimates" : "AI cost by business"}</h2>
        <p className="muted">Based on 30 days of customer messages. Excludes other costs.
          {cost === "" && " Set a rate in Settings to see estimates."}</p>
        <ReportTable headings={headings} rows={rows} onOpen={onOpen} />
      </div>
    </>
  );
}
