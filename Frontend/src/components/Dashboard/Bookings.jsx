import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getErrorMessage } from "../../services/api";
import { businessService, formatDate } from "../../services/businessService";

export default function Bookings() {
  const [bookings, setBookings] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    businessService.getBookings().then(setBookings).catch((err) => setError(getErrorMessage(err)));
  }, []);

  async function setStatus(booking, status) {
    setError("");
    try {
      await businessService.setBookingStatus(booking.id, status);
      setBookings((prev) => prev.map((b) => (b.id === booking.id ? { ...b, status } : b)));
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }

  return (
    <>
      <h1>Bookings</h1>
      <p className="muted">Booking requests the assistant took. Call the customer, then confirm or cancel.</p>

      {error && <div className="error">{error}</div>}
      {bookings === null ? (
        !error && <p className="muted">Loading…</p>
      ) : bookings.length === 0 ? (
        <div className="card empty">No bookings yet.</div>
      ) : (
        <table>
          <thead>
            <tr><th>When</th><th>Service</th><th>Customer</th><th>Note</th><th>Status</th><th /></tr>
          </thead>
          <tbody>
            {bookings.map((b) => (
              <tr key={b.id} className={b.status}>
                <td>{formatDate(b.starts_at)}</td>
                <td>{b.service}</td>
                <td>{b.name}<br /><a href={`tel:${b.phone}`}>{b.phone}</a></td>
                <td>{b.note}</td>
                <td>
                  <select value={b.status} onChange={(e) => setStatus(b, e.target.value)}
                          className={`status ${b.status}`}>
                    <option value="new">New</option>
                    <option value="confirmed">Confirmed</option>
                    <option value="cancelled">Cancelled</option>
                  </select>
                </td>
                <td className="actions">
                  {b.conversation_id && <Link to={`/dashboard/conversations?open=${b.conversation_id}`}>Chat</Link>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
