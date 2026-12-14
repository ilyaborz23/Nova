import { useEffect, useRef, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { usePreferences } from "../../context/PreferencesContext";
import { getErrorMessage } from "../../services/api";
import { businessService } from "../../services/businessService";

const PAGE = 50;
const TEMPLATE =
  "id,title,price,old_price,category,description,url,cart_url,images,in_stock,rating,rating_count\n" +
  "SKU-1,Down jacket,959.90,1599.90,Jackets,Warm down jacket for strong cold," +
  "https://shop.example.com/products/down-jacket,https://shop.example.com/cart/add?id=1," +
  "https://shop.example.com/img/1.jpg | https://shop.example.com/img/2.jpg,yes,4.9,71\n";

function downloadTemplate() {
  const url = URL.createObjectURL(new Blob(["﻿" + TEMPLATE], { type: "text/csv;charset=utf-8" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: "nova-products.csv" });
  a.click();
  URL.revokeObjectURL(url);
}

// The catalog the bot shows as cards in the chat: from the business's store (Shopify / WooCommerce) or a CSV file
export default function Products() {
  const { business, setBusiness } = useAuth();
  const { t } = usePreferences();
  const [products, setProducts] = useState(null);
  const [total, setTotal] = useState(0);
  const [shopUrl, setShopUrl] = useState(business.shop_url || "");
  const [busy, setBusy] = useState("");
  const [message, setMessage] = useState(null);
  const fileRef = useRef(null);

  function load() {
    return businessService.getProducts(0, PAGE).then((page) => {
      setProducts(page.items);
      setTotal(page.total);
    });
  }

  useEffect(() => {
    load().catch((err) => setMessage({ ok: false, text: getErrorMessage(err) }));
  }, []);

  async function run(kind, action, success) {
    setBusy(kind);
    setMessage(null);
    try {
      const result = await action();
      await load();
      setMessage({ ok: true, text: success(result) });
    } catch (err) {
      setMessage({ ok: false, text: getErrorMessage(err) });
    } finally {
      setBusy("");
    }
  }

  function importStore(e) {
    e.preventDefault();
    run("store", () => businessService.importStore(shopUrl), (r) => {
      setShopUrl(r.shop_url);
      const currency = r.currency || business.currency;
      setBusiness({ ...business, shop_url: r.shop_url, shop_platform: r.platform, currency });
      const text = t("products.imported", r.imported);
      return r.currency && r.currency !== business.currency ? `${text} ${t("products.currencySet", r.currency)}` : text;
    });
  }

  function disconnect() {
    if (!confirm(t("products.confirmDisconnect"))) return;
    run("store", () => businessService.disconnectStore(), () => {
      setShopUrl("");
      setBusiness({ ...business, shop_url: null, shop_platform: null });
      return t("products.disconnected");
    });
  }

  function uploadCsv(e) {
    const file = e.target.files[0];
    if (!file) return;
    run("csv", () => businessService.uploadProducts(file), (r) => t("products.imported", r.imported))
      .finally(() => { fileRef.current.value = ""; });
  }

  function removeAll() {
    if (!confirm(t("products.confirmDeleteAll"))) return;
    run("delete", () => businessService.deleteProducts(), () => t("products.deleted"));
  }

  async function remove(p) {
    try {
      await businessService.deleteProduct(p.id);
      setProducts((prev) => prev.filter((x) => x.id !== p.id));
      setTotal((n) => n - 1);
    } catch (err) {
      setMessage({ ok: false, text: getErrorMessage(err) });
    }
  }

  async function loadMore() {
    try {
      const page = await businessService.getProducts(products.length, PAGE);
      setProducts((prev) => [...prev, ...page.items]);
      setTotal(page.total);
    } catch (err) {
      setMessage({ ok: false, text: getErrorMessage(err) });
    }
  }

  // fields: { currency } (of the catalog's prices) or { display_currency } (the chat converts into it; "" = no)
  async function setCurrency(fields) {
    try {
      setBusiness(await businessService.updateBusiness(fields));
    } catch (err) {
      setMessage({ ok: false, text: getErrorMessage(err) });
    }
  }

  const price = (value) => (value == null ? "—" : `${value} ${business.currency}`);

  return (
    <>
      <h1>{t("products.title")}</h1>
      <p className="muted">{t("products.intro")}</p>

      {/* Products in the chat come with the Shop plan (and the free trial) */}
      {business.features?.products === false && <div className="card plan-note">{t("plan.productsOnly")}</div>}

      {business.features?.products !== false && <div className="product-sources">
        <form className="card form" onSubmit={importStore}>
          <h2>{t("products.store")}</h2>
          <p className="muted">{t("products.storeHint")}</p>
          {business.shop_platform && (
            <small className="muted">{t("products.connected", business.shop_platform === "shopify" ? "Shopify" : "WooCommerce")}</small>
          )}
          <input value={shopUrl} onChange={(e) => setShopUrl(e.target.value)} dir="ltr" required
                 placeholder="myshop.co.il" maxLength={500} aria-label={t("products.store")} />
          <div className="row-buttons">
            <button className="primary" disabled={Boolean(busy)}>
              {busy === "store" ? t("products.importing") : business.shop_url ? t("products.sync") : t("products.import")}
            </button>
            {business.shop_url && (
              <button type="button" className="link danger" onClick={disconnect} disabled={Boolean(busy)}>
                {t("products.disconnect")}
              </button>
            )}
          </div>
        </form>

        <div className="card form">
          <h2>{t("products.csv")}</h2>
          <p className="muted">{t("products.csvHint")}</p>
          <div className="row-buttons">
            <label className={`primary upload ${busy ? "disabled" : ""}`}>
              {busy === "csv" ? t("products.importing") : t("products.uploadCsv")}
              <input ref={fileRef} type="file" accept=".csv,text/csv" onChange={uploadCsv} disabled={Boolean(busy)} hidden />
            </label>
            <button type="button" className="link" onClick={downloadTemplate}>{t("products.template")}</button>
          </div>
        </div>
      </div>}

      {message && <div className={message.ok ? "success" : "error"}>{message.text}</div>}

      <div className="toolbar">
        <strong>{t("products.count", total)}</strong>
        <label className="inline-select">
          {t("products.currency")}
          <select value={business.currency} onChange={(e) => setCurrency({ currency: e.target.value })}>
            {["ILS", "USD", "EUR", "GBP"].map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </label>
        <label className="inline-select" title={t("products.displayHint")}>
          {t("products.displayCurrency")}
          <select value={business.display_currency || ""}
                  onChange={(e) => setCurrency({ display_currency: e.target.value })}>
            <option value="">{t("products.displayAsStore")}</option>
            {["ILS", "USD", "EUR", "GBP"].filter((c) => c !== business.currency)
              .map((c) => <option key={c} value={c}>≈ {c}</option>)}
          </select>
        </label>
        {total > 0 && (
          <button className="link danger" onClick={removeAll} disabled={Boolean(busy)}>{t("products.deleteAll")}</button>
        )}
      </div>

      {products === null ? (
        <p className="muted">{t("dash.loading")}</p>
      ) : products.length === 0 ? (
        <div className="card empty">{t("products.empty")}</div>
      ) : (
        <table className="cards products">
          <thead>
            <tr><th /><th>{t("products.name")}</th><th>{t("products.category")}</th><th>{t("products.price")}</th>
              <th>{t("products.stock")}</th><th /></tr>
          </thead>
          <tbody>
            {products.map((p) => (
              <tr key={p.id}>
                <td className="thumb">
                  {/^https:\/\//.test(p.images[0] || "") ? <img src={p.images[0]} alt="" loading="lazy" /> : null}
                </td>
                <td className="title" dir="auto">
                  {p.url ? <a href={p.url} target="_blank" rel="noopener noreferrer">{p.title}</a> : p.title}
                </td>
                <td data-label={t("products.category")} dir="auto">{p.category || "—"}</td>
                <td data-label={t("products.price")}>
                  {price(p.price)}{p.compare_price != null && <s className="muted"> {p.compare_price}</s>}
                </td>
                <td data-label={t("products.stock")}>{p.in_stock ? t("products.inStock") : t("products.soldOut")}</td>
                <td className="actions">
                  <button className="link danger" onClick={() => remove(p)}>{t("dash.delete")}</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {products && products.length < total && (
        <button className="secondary" onClick={loadMore}>{t("conv.more")}</button>
      )}
    </>
  );
}
