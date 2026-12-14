import { useEffect, useRef, useState } from "react";

// What an assistant message shows besides its text: product cards and answer buttons

function formatPrice(value, currency, lang) {
  if (value == null) return "";
  try {
    return new Intl.NumberFormat(lang === "he" ? "he-IL" : lang === "ru" ? "ru-RU" : "en-US", {
      style: "currency", currency: currency || "ILS", maximumFractionDigits: value % 1 ? 2 : 0,
    }).format(value);
  } catch {
    return `${value} ${currency || ""}`;
  }
}

// Only https pictures from the catalog; anything else is not shown
const safeImage = (src) => (/^https:\/\//i.test(src || "") ? src : null);

const ARROW = <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6"
                   strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m9 6 6 6-6 6" /></svg>;

// The product's pictures: swipe or the dots
function Gallery({ images, title }) {
  const pictures = (images || []).map(safeImage).filter(Boolean);
  const [index, setIndex] = useState(0);
  const slidesRef = useRef(null);
  if (!pictures.length) return <div className="gallery empty" aria-hidden="true">🛍️</div>;

  function go(i) {
    const slides = slidesRef.current;
    slides.scrollTo({ left: i * slides.clientWidth, behavior: "smooth" });
  }

  return (
    <div className="gallery">
      <div className="slides" dir="ltr" ref={slidesRef}
           onScroll={(e) => setIndex(Math.round(e.currentTarget.scrollLeft / e.currentTarget.clientWidth))}>
        {pictures.map((src, i) => (
          <img key={src} src={src} alt={i === 0 ? title : ""} loading="lazy" referrerPolicy="no-referrer" />
        ))}
      </div>
      {pictures.length > 1 && (
        <>
          <div className="dots" dir="ltr">
            {pictures.map((src, i) => (
              <button key={src} type="button" className={i === index ? "on" : ""} onClick={() => go(i)}
                      aria-label={`${i + 1} / ${pictures.length}`} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}

function ProductCard({ product, isPick, reason, currency, display, t, lang, cart, onSimilar }) {
  // Sizes / colors to choose from (a product with one unnamed variant has none)
  const options = product.variants.filter((v) => v.title);
  const [variantId, setVariantId] = useState(
    () => (options.find((v) => v.available) || product.variants.find((v) => v.available) || product.variants[0])?.id
  );
  const [state, setState] = useState("idle"); // idle | adding | added | failed
  const variant = product.variants.find((v) => v.id === variantId);
  const price = variant?.price ?? product.price;
  // Prices read the same way in every card, whatever the language of its title
  const priceDir = lang === "he" ? "rtl" : "ltr";
  // Straight into the cart on Shopify / WooCommerce; on any other store through the product's cart link
  const canAdd = Boolean(cart && ((cart.direct && variant?.available) || product.cart_url));

  async function add() {
    if (!(cart.direct && variant?.available)) {
      cart.openLink(product.cart_url); // the store's page takes over (it shows its own cart)
      return;
    }
    setState("adding");
    setState((await cart.add(variant.id)) ? "added" : "failed");
  }

  return (
    <article className={`product-card ${isPick ? "pick" : ""}`}>
      <Gallery images={product.images} title={product.title} />
      <div className="product-body" dir="auto">
        {isPick && <span className="pick-badge">{t.ourPick}</span>}
        <h3>{product.title}</h3>
        {isPick && reason && (
          <p className="reason"><b>{t.whyFits}</b> {reason}</p>
        )}
        {!isPick && product.description && <p className="desc">{product.description}</p>}
        {product.rating != null && (
          <div className="rating" dir="ltr">
            <span aria-hidden="true">★</span> {product.rating.toFixed(1)}
            {product.rating_count ? <small> ({product.rating_count})</small> : null}
          </div>
        )}
        {display ? (
          // Converted at the day's rate: about, in whole units; the store's own price under it
          <>
            <div className="price" dir={priceDir}>
              {price != null && <b>≈ {formatPrice(Math.round(price * display.rate), display.currency, lang)}</b>}
              {product.compare_price != null && (
                <s>{formatPrice(Math.round(product.compare_price * display.rate), display.currency, lang)}</s>
              )}
            </div>
            {price != null && (
              <small className="store-price" dir={priceDir}>{formatPrice(Number(price), currency, lang)} · {t.storePrice}</small>
            )}
          </>
        ) : (
          <div className="price" dir={priceDir}>
            {price != null && <b>{formatPrice(price, currency, lang)}</b>}
            {product.compare_price != null && <s>{formatPrice(product.compare_price, currency, lang)}</s>}
          </div>
        )}

        {product.in_stock && options.length > 1 && (
          <select value={variantId} onChange={(e) => { setVariantId(e.target.value); setState("idle"); }}
                  aria-label={t.chooseOption}>
            {options.map((v) => (
              <option key={v.id} value={v.id} disabled={!v.available}>
                {v.title}{v.available ? "" : ` · ${t.soldOut}`}
              </option>
            ))}
          </select>
        )}

        {!product.in_stock ? (
          <span className="sold-out">{t.soldOut}</span>
        ) : state === "added" ? (
          <div className="added">
            <span>✓ {t.addedToCart}</span>
            <button type="button" className="link" onClick={cart.open}>{t.goToCart}</button>
          </div>
        ) : canAdd ? (
          <button type="button" className="add" onClick={add} disabled={state === "adding"}>
            {state === "adding" ? "…" : t.addToCart}
          </button>
        ) : product.url ? (
          <a className="add" href={product.url} target="_blank" rel="noopener noreferrer">{t.viewProduct}</a>
        ) : null}
        {state === "failed" && <small className="cart-error">{t.cartError}</small>}
        {state !== "added" && canAdd && product.url && (
          <a className="link" href={product.url} target="_blank" rel="noopener noreferrer">{t.viewProduct}</a>
        )}

        <button type="button" className="similar" onClick={() => onSimilar(product.id)}>
          <svg width="14" height="14" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
            <rect x="3" y="3" width="8" height="8" rx="2" /><rect x="13" y="3" width="8" height="8" rx="2" />
            <rect x="3" y="13" width="8" height="8" rx="2" /><rect x="13" y="13" width="8" height="8" rx="2" />
          </svg>
          {t.similar}
        </button>
      </div>
    </article>
  );
}

// A row of cards: swipe on a phone, the arrows with a mouse (one card per click)
export function ProductCards({ card, t, lang, cart, onSimilar }) {
  const rowRef = useRef(null);
  const [edges, setEdges] = useState({ back: false, forward: false });

  // How far the row is scrolled from its start (scrollLeft is negative in a right-to-left row)
  function update() {
    const row = rowRef.current;
    if (!row) return;
    const moved = Math.abs(row.scrollLeft);
    setEdges({ back: moved > 4, forward: moved < row.scrollWidth - row.clientWidth - 4 });
  }

  useEffect(update, [card]);

  function step(direction) {
    const row = rowRef.current;
    const first = row.querySelector(".product-card");
    const distance = (first ? first.offsetWidth + 10 : row.clientWidth * 0.8) * direction;
    const rtl = getComputedStyle(row).direction === "rtl";
    row.scrollBy({ left: rtl ? -distance : distance, behavior: "smooth" });
  }

  if (!card.items?.length) return null;
  return (
    <div className="product-carousel">
      <div className="product-row" ref={rowRef} onScroll={update}>
        {card.items.map((p) => (
          <ProductCard key={p.id} product={p} isPick={p.id === card.recommended} reason={card.reason}
                       currency={card.currency} display={card.display} t={t} lang={lang} cart={cart} onSimilar={onSimilar} />
        ))}
      </div>
      {edges.back && (
        <button type="button" className="row-arrow back" onClick={() => step(-1)} aria-label={t.previous}>{ARROW}</button>
      )}
      {edges.forward && (
        <button type="button" className="row-arrow forward" onClick={() => step(1)} aria-label={t.next}>{ARROW}</button>
      )}
    </div>
  );
}

// A question with answer buttons. Once answered it folds into "question / ✓ answer".
export function Choices({ card, answer, active, onChoose }) {
  if (answer) {
    return (
      <div className="choice-answered" dir="auto">
        <span className="check" aria-hidden="true">✓</span>
        <span>{card.question && <small>{card.question}</small>}<b>{answer}</b></span>
      </div>
    );
  }
  const withImages = card.options.some((o) => safeImage(o.image));
  return (
    <div className="choices" dir="auto">
      {/* buttons written by the bot under its own question have no question of their own */}
      {card.question && <p>{card.question}</p>}
      <div className={withImages ? "options with-images" : "options"}>
        {card.options.map((o) => (
          <button key={o.label} type="button" disabled={!active} onClick={() => onChoose(o.label)}>
            {withImages && (safeImage(o.image)
              ? <img src={safeImage(o.image)} alt="" loading="lazy" referrerPolicy="no-referrer" />
              : <span className="no-image" />)}
            <span>{o.label}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
