import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService, formatDate } from "../../services/businessService";

export default function Bookings() {
  const { t } = usePreferences();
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
      <h1>{t("bookings.title")}</h1>
      <p className="muted">{t("bookings.intro")}</p>

      {error && <div className="error">{error}</div>}
      {bookings === null ? (
        !error && <p className="muted">{t("dash.loading")}</p>
      ) : bookings.length === 0 ? (
        <div className="card empty">{t("bookings.empty")}</div>
      ) : (
        <table className="cards">
          <thead>
            <tr>
              <th>{t("bookings.when")}</th><th>{t("bookings.service")}</th><th>{t("bookings.customer")}</th>
              <th>{t("bookings.note")}</th><th>{t("bookings.status")}</th><th />
            </tr>
          </thead>
          <tbody>
            {bookings.map((b) => (
              <tr key={b.id} className={b.status}>
                <td className="title">{formatDate(b.starts_at)}{b.ends_at && ` – ${b.ends_at.slice(11, 16)}`}</td>
                <td data-label={t("bookings.service")}>{b.service}</td>
                <td data-label={t("bookings.customer")}><span>{b.name}<br /><a href={`tel:${b.phone}`} dir="ltr">{b.phone}</a></span></td>
                <td data-label={t("bookings.note")}>{b.note}</td>
                <td data-label={t("bookings.status")}>
                  <select value={b.status} onChange={(e) => setStatus(b, e.target.value)}
                          className={`status ${b.status}`}>
                    {b.status === "new" && <option value="new">{t("bookings.new")}</option>}
                    <option value="confirmed">{t("bookings.confirmed")}</option>
                    <option value="cancelled">{t("bookings.cancelled")}</option>
                  </select>
                </td>
                <td className="actions">
                  {b.conversation_id && <Link to={`/dashboard/conversations?open=${b.conversation_id}`}>{t("dash.chat")}</Link>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
