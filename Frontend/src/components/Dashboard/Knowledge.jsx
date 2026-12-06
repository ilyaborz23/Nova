import { useEffect, useRef, useState } from "react";
import { getErrorMessage } from "../../services/api";
import { businessService, formatDate } from "../../services/businessService";

export default function Knowledge() {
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
    if (!confirm(`Delete "${doc.filename}"? The bot will stop using it.`)) return;
    try {
      await businessService.deleteDocument(doc.id);
      setDocuments((prev) => prev.filter((d) => d.id !== doc.id));
    } catch (err) {
      setError(getErrorMessage(err));
    }
  }

  return (
    <>
      <h1>Knowledge base</h1>
      <p className="muted">
        Upload your price list, FAQ, menu or policies (.pdf, .txt, .md, up to 5 MB).
        For each question the assistant finds the matching parts of these documents and answers from them.
      </p>

      <div className="toolbar">
        <label className={`primary upload ${isUploading ? "disabled" : ""}`}>
          {isUploading ? "Reading the document…" : "Upload document"}
          <input ref={fileRef} type="file" accept=".pdf,.txt,.md" onChange={upload} disabled={isUploading} hidden />
        </label>
      </div>

      {error && <div className="error">{error}</div>}

      {documents === null ? (
        <p className="muted">Loading…</p>
      ) : documents.length === 0 ? (
        <div className="card empty">No documents yet.</div>
      ) : (
        <table>
          <thead>
            <tr><th>File</th><th>Parts</th><th>Uploaded</th><th /></tr>
          </thead>
          <tbody>
            {documents.map((d) => (
              <tr key={d.id}>
                <td>{d.filename}</td>
                <td>{d.chunk_count}</td>
                <td>{formatDate(d.created_at)}</td>
                <td className="actions">
                  <button className="link danger" onClick={() => remove(d)}>Delete</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}
