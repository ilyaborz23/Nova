import { useEffect, useRef, useState } from "react";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService, formatDate } from "../../services/businessService";

export default function Knowledge() {
  const { t } = usePreferences();
  const [documents, setDocuments] = useState(null);
  const [error, setError] = useState("");
  const [isUploading, setIsUploading] = useState(false);
  const fileRef = useRef(null);

  useEffect(() => {
    businessService.getDocuments().then(setDocuments).catch((err) => setError(getErrorMessage(err)));
  }, []);

  async function upload(e) {
    const file = e.target.files[0];
    if (!file) return;
    setError("");
    setIsUploading(true);
    try {
      const document = await businessService.uploadDocument(file);
      setDocuments((prev) => [document, ...prev]);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setIsUploading(false);
      fileRef.current.value = "";
    }
  }

  async function remove(doc) {
    if (!confirm(t("knowledge.confirmDelete", doc.filename))) return;
    try {
      await businessService.deleteDocument(doc.id);
      setDocuments((prev) => prev.filter((d) => d.id !== doc.id));
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }

  return (
    <>
      <h1>{t("knowledge.title")}</h1>
      <p className="muted">{t("knowledge.intro")}</p>

      <div className="toolbar">
        <label className={`primary upload ${isUploading ? "disabled" : ""}`}>
          {isUploading ? t("knowledge.reading") : t("knowledge.upload")}
          <input ref={fileRef} type="file" accept=".pdf,.txt,.md" onChange={upload} disabled={isUploading} hidden />
        </label>
      </div>

      {error && <div className="error">{error}</div>}

      {documents === null ? (
        <p className="muted">{t("dash.loading")}</p>
      ) : documents.length === 0 ? (
        <div className="card empty">{t("knowledge.empty")}</div>
      ) : (
        <table className="cards">
          <thead>
            <tr><th>{t("knowledge.file")}</th><th>{t("knowledge.parts")}</th><th>{t("knowledge.uploaded")}</th><th /></tr>
          </thead>
          <tbody>
            {documents.map((d) => (
              <tr key={d.id}>
                <td className="title" dir="auto">{d.filename}</td>
                <td data-label={t("knowledge.parts")}>{d.chunk_count}</td>
                <td data-label={t("knowledge.uploaded")}>{formatDate(d.created_at)}</td>
                <td className="actions">
                  <button className="link danger" onClick={() => remove(d)}>{t("dash.delete")}</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
