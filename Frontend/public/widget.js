/*
 * Nova chat widget. Add to any site, before </body>:
 *   <script src="https://YOUR-NOVA-HOST/widget.js" data-business="your-chat-address" defer></script>
 *
 * It adds a round chat button in the business's color and icon. A click opens the chat
 * (an iframe of the Nova app) above it, in the bottom corner. Optional attributes:
 *   data-position="left"   button on the bottom left (otherwise the side chosen in the Nova dashboard)
 *   data-theme="dark"      the chat's dark (or "light") style, e.g. to match the site's own dark mode
 *
 * A few seconds after the page opens, a greeting bubble (and up to two questions) pops up next to the button,
 * unless the business turned it off. Closing it, or opening the chat, keeps it away for a day.
 *
 * The chat's product cards add to the store's own cart: the chat asks this script, which runs on the store's
 * page, to do it. Shopify (/cart/add.js) and WooCommerce (?wc-ajax=add_to_cart) are called directly; on any
 * other store a product can have an "add to cart" link of that store, which is opened here.
 */
(function () {
  var script = document.currentScript;
  var slug = script && script.getAttribute("data-business");
  if (!slug) {
    console.error('Nova widget: add data-business="your-chat-address" to the script tag');
    return;
  }
  if (document.getElementById("nova-launcher")) return; // the script was added twice

  var origin = new URL(script.src).origin;
  var fixedSide = script.getAttribute("data-position"); // set on the tag: wins over the dashboard setting
  var style = script.getAttribute("data-theme");

  var CLOSE_ICON =
    '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>';
  // A smiling chat bubble, the default icon when the business has not uploaded its own
  function defaultIcon(color) {
    return (
      '<svg width="34" height="34" viewBox="0 0 40 40" aria-hidden="true">' +
      '<path d="M20 6c-8 0-14 5.6-14 12.6 0 3.9 1.9 7.4 4.9 9.7L10 34l6.2-3.1c1.2.3 2.5.4 3.8.4 8 0 14-5.6 14-12.7S28 6 20 6Z" fill="#fff"/>' +
      '<circle cx="15" cy="17" r="1.9" fill="' + color + '"/><circle cx="25" cy="17" r="1.9" fill="' + color + '"/>' +
      '<path d="M14.5 21.5c1.4 2 3.3 3 5.5 3s4.1-1 5.5-3" fill="none" stroke="' + color + '" stroke-width="2" stroke-linecap="round"/></svg>'
    );
  }

  var css = document.createElement("style");
  css.id = "nova-widget-style";
  css.textContent =
    "#nova-launcher{position:fixed;bottom:20px;z-index:2147483646;width:64px;height:64px;" +
    "padding:0;border:none;border-radius:50%;cursor:pointer;display:none;place-items:center;" +
    "background:var(--nova-brand,#6d4aff);box-shadow:0 10px 28px rgba(30,20,80,.35);" +
    "transition:transform .2s ease,box-shadow .2s ease;animation:nova-pop .35s ease-out}" +
    "#nova-launcher:hover{transform:scale(1.07);box-shadow:0 14px 34px rgba(30,20,80,.42)}" +
    "#nova-launcher:focus-visible{outline:3px solid #fff;outline-offset:2px}" +
    "#nova-launcher img{width:100%;height:100%;object-fit:cover;display:block;border-radius:50%}" +
    // green "online" dot and the "1" of the greeting waiting to be read
    "#nova-launcher .nova-dot{position:absolute;bottom:3px;width:13px;height:13px;border-radius:50%;" +
    "background:#22c55e;border:2px solid #fff}" +
    "#nova-launcher.nova-right .nova-dot{right:3px}#nova-launcher.nova-left .nova-dot{left:3px}" +
    "#nova-launcher .nova-badge{position:absolute;top:-4px;min-width:20px;height:20px;padding:0 5px;" +
    "border-radius:10px;background:#ef4444;color:#fff;font:700 12px/20px system-ui,sans-serif;text-align:center;" +
    "box-sizing:border-box;border:2px solid #fff}" +
    "#nova-launcher.nova-right .nova-badge{right:-4px}#nova-launcher.nova-left .nova-badge{left:-4px}" +
    "#nova-launcher.nova-open .nova-dot,#nova-launcher.nova-open .nova-badge{display:none}" +
    // the greeting bubble and its questions, above the button
    "#nova-teaser{position:fixed;bottom:96px;z-index:2147483646;display:flex;flex-direction:column;gap:8px;" +
    "max-width:min(300px,calc(100vw - 40px));font:15px/1.45 system-ui,-apple-system,'Segoe UI',Roboto,Arial,sans-serif;" +
    "animation:nova-up .35s ease-out}" +
    "#nova-teaser.nova-right{right:20px;align-items:flex-end}#nova-teaser.nova-left{left:20px;align-items:flex-start}" +
    "#nova-teaser .nova-bubble{position:relative}" +
    "#nova-teaser .nova-say{display:block;width:100%;margin:0;padding:12px 16px;border:none;border-radius:16px;" +
    "background:#fff;color:#1f1f24;font:inherit;text-align:start;cursor:pointer;" +
    "box-shadow:0 10px 30px rgba(20,20,60,.22)}" +
    "#nova-teaser .nova-say b{display:block;margin-bottom:2px;font-size:12px;color:#6e6e80}" +
    "#nova-teaser .nova-x{position:absolute;top:-9px;width:24px;height:24px;padding:0;border:none;border-radius:50%;" +
    "background:#fff;color:#555;font:16px/24px system-ui,sans-serif;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.25)}" +
    "#nova-teaser.nova-right .nova-x{left:-9px}#nova-teaser.nova-left .nova-x{right:-9px}" +
    "#nova-teaser .nova-ask{margin:0;padding:8px 14px;border:1px solid rgba(0,0,0,.08);border-radius:999px;background:#fff;" +
    "color:#1f1f24;font:inherit;font-size:14px;cursor:pointer;box-shadow:0 6px 18px rgba(20,20,60,.16)}" +
    "#nova-teaser button:hover{filter:brightness(.97)}" +
    "#nova-teaser button:focus-visible{outline:3px solid var(--nova-brand,#6d4aff);outline-offset:2px}" +
    "@keyframes nova-up{from{transform:translateY(10px);opacity:0}to{transform:none;opacity:1}}" +
    "@media (prefers-reduced-motion:reduce){#nova-teaser,#nova-launcher{animation:none}}" +
    "#nova-launcher.nova-open img{display:none}" +
    "@keyframes nova-pop{from{transform:scale(.4);opacity:0}to{transform:scale(1);opacity:1}}" +
    "#nova-launcher.nova-right,#nova-frame.nova-right{right:20px}" +
    "#nova-launcher.nova-left,#nova-frame.nova-left{left:20px}" +
    "#nova-frame.nova-right{transform-origin:bottom right}#nova-frame.nova-left{transform-origin:bottom left}" +
    "#nova-frame{position:fixed;bottom:96px;z-index:2147483647;width:480px;height:820px;" +
    "max-width:calc(100vw - 40px);max-height:calc(100vh - 110px);border:none;border-radius:20px;background:#f6f6fb;" +
    "box-shadow:0 18px 50px rgba(30,20,80,.28);opacity:0;visibility:hidden;pointer-events:none;" +
    "transform:translateY(16px) scale(.97);" +
    "transition:opacity .22s ease,transform .22s ease,visibility 0s linear .22s}" +
    "#nova-frame.nova-open{opacity:1;visibility:visible;pointer-events:auto;transform:none;" +
    "transition:opacity .22s ease,transform .22s ease}" +
    // Phones (also held sideways): the chat takes the whole screen; its own header has the close button
    "@media (max-width:520px),(max-height:500px) and (pointer:coarse){#nova-frame,#nova-frame.nova-left,#nova-frame.nova-right{inset:0;width:100%;height:100%;max-width:none;max-height:none;border-radius:0}" +
    "#nova-launcher.nova-open{display:none !important}#nova-teaser .nova-ask{display:none}" +
    "#nova-teaser{bottom:92px}}";
  document.head.appendChild(css);

  var launcher = document.createElement("button");
  launcher.id = "nova-launcher";
  launcher.type = "button";
  launcher.setAttribute("aria-label", "Open chat");

  // The chat loads right away but hidden, so it opens instantly and tells us the business's look
  var frame = document.createElement("iframe");
  frame.id = "nova-frame";
  frame.title = "Chat";
  frame.setAttribute("aria-hidden", "true");
  frame.src = origin + "/chat/" + encodeURIComponent(slug) + "?embed=1" +
    (style === "dark" || style === "light" ? "&theme=" + style : "");

  var config = null;
  var isOpen = false;
  var teaser = null;       // the greeting bubble, while it is shown
  var teaserTimer = null;
  var TEASER_KEY = "nova-teaser:" + slug;
  var TEASER_PAUSE = 24 * 60 * 60 * 1000; // after it was closed or the chat opened: not again for a day

  function teaserWasSeen() {
    try {
      return Date.now() - Number(localStorage.getItem(TEASER_KEY) || 0) < TEASER_PAUSE;
    } catch {
      return false;
    }
  }

  function hideTeaser(remember) {
    clearTimeout(teaserTimer);
    if (teaser) teaser.remove();
    teaser = null;
    if (remember) {
      try { localStorage.setItem(TEASER_KEY, String(Date.now())); } catch { /* ignore */ }
    }
    render();
  }

  // A question under the greeting: open the chat and ask it, or open its link
  function ask(reply) {
    hideTeaser(true);
    if (reply.url) {
      if (reply.url.charAt(0) === "/") window.location.href = origin + reply.url; // a page of the Nova site
      else window.open(reply.url, "_blank", "noopener");
      return;
    }
    setOpen(true);
    if (frame.contentWindow) {
      frame.contentWindow.postMessage({ source: "nova-widget", type: "ask", text: reply.label }, origin);
    }
  }

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text) node.textContent = text; // the business's texts are never read as HTML
    return node;
  }

  function showTeaser() {
    var data = config && config.teaser;
    // the widget may have been taken off the page meanwhile (Nova's own site does that between pages)
    if (!data || isOpen || teaser || teaserWasSeen() || !document.body.contains(launcher)) return;
    teaser = el("div");
    teaser.id = "nova-teaser";
    teaser.dir = data.dir === "rtl" ? "rtl" : "ltr";
    teaser.setAttribute("role", "complementary");
    teaser.setAttribute("aria-label", config.name || "Chat");

    var bubble = el("div", "nova-bubble");
    var say = el("button", "nova-say");
    say.type = "button";
    if (config.name) say.appendChild(el("b", "", config.name));
    say.appendChild(document.createTextNode(String(data.text || "").slice(0, 300)));
    say.addEventListener("click", function () {
      hideTeaser(true);
      setOpen(true);
    });
    var close = el("button", "nova-x", "×");
    close.type = "button";
    close.setAttribute("aria-label", data.close || "Close");
    close.addEventListener("click", function () {
      hideTeaser(true);
    });
    bubble.appendChild(say);
    bubble.appendChild(close);
    teaser.appendChild(bubble);

    (data.replies || []).slice(0, 2).forEach(function (reply) {
      if (!reply || !reply.label) return;
      var button = el("button", "nova-ask", String(reply.label).slice(0, 60));
      button.type = "button";
      button.addEventListener("click", function () {
        ask(reply);
      });
      teaser.appendChild(button);
    });

    document.body.appendChild(teaser);
    render();
  }

  function render() {
    var color = (config && config.color) || "#6d4aff";
    var side = fixedSide || (config && config.position);
    side = side === "left" ? "left" : "right";
    launcher.style.setProperty("--nova-brand", color);
    if (config && config.chatBg) frame.style.background = config.chatBg;
    ["left", "right"].forEach(function (s) {
      launcher.classList.toggle("nova-" + s, s === side);
      frame.classList.toggle("nova-" + s, s === side);
      if (teaser) teaser.classList.toggle("nova-" + s, s === side);
    });
    launcher.classList.toggle("nova-open", isOpen);
    frame.classList.toggle("nova-open", isOpen);
    frame.setAttribute("aria-hidden", isOpen ? "false" : "true");
    launcher.style.background = "";
    if (isOpen) {
      launcher.innerHTML = CLOSE_ICON;
    } else if (config && config.avatarUrl) {
      // A logo sits on the chat's own message color (light or dark style), not on the main color
      launcher.style.background = config.bubble || "#fff";
      launcher.innerHTML = "";
      var img = document.createElement("img");
      img.src = config.avatarUrl;
      img.alt = "";
      launcher.appendChild(img);
    } else {
      launcher.innerHTML = defaultIcon(color);
    }
    if (!isOpen) {
      launcher.appendChild(el("span", "nova-dot"));
      if (teaser) launcher.appendChild(el("span", "nova-badge", "1"));
    }
    var label = isOpen ? "Close chat" : "Chat with " + ((config && config.name) || "us");
    launcher.setAttribute("aria-label", label);
    launcher.title = label;
  }

  function setOpen(open) {
    if (open && teaser) hideTeaser(true);
    isOpen = open;
    render();
    if (open && frame.contentWindow) {
      frame.contentWindow.postMessage({ source: "nova-widget", type: "opened" }, origin);
    }
    if (!open) launcher.focus();
  }

  launcher.addEventListener("click", function () {
    setOpen(!isOpen);
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && isOpen) setOpen(false);
  });

  // Which store platform this page runs on (its cart is reached from the page itself)
  function platform() {
    if (window.Shopify) return "shopify";
    if (window.wc_add_to_cart_params || window.woocommerce_params) return "woocommerce";
    return null;
  }

  // Shopify's cart is on the store's own address (also for stores in a sub-folder per language)
  function shopRoot() {
    var root = window.Shopify && window.Shopify.routes && window.Shopify.routes.root;
    return typeof root === "string" && root.charAt(0) === "/" ? root : "/";
  }

  function answerChat(message) {
    if (frame.contentWindow) frame.contentWindow.postMessage(Object.assign({ source: "nova-widget" }, message), origin);
  }

  function addToCart(data) {
    var item = String(data.variantId || "");
    var quantity = Math.min(Math.max(parseInt(data.quantity, 10) || 1, 1), 10);
    function done(ok) {
      answerChat({ type: "cart-result", id: data.id, ok: ok });
    }
    if (!/^\d{1,30}$/.test(item)) return done(false);

    if (platform() === "shopify") {
      fetch(shopRoot() + "cart/add.js", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ items: [{ id: Number(item), quantity: quantity }] }),
      })
        .then(function (response) {
          done(response.ok);
          // Many themes refresh their cart icon on this event
          if (response.ok) document.documentElement.dispatchEvent(new CustomEvent("cart:refresh", { bubbles: true }));
        })
        .catch(function () { done(false); });
    } else if (platform() === "woocommerce") {
      var params = window.wc_add_to_cart_params || {};
      var url = params.wc_ajax_url ? params.wc_ajax_url.replace("%%endpoint%%", "add_to_cart") : "/?wc-ajax=add_to_cart";
      var body = new URLSearchParams({ product_id: item, quantity: String(quantity) });
      fetch(url, { method: "POST", credentials: "same-origin", body: body })
        .then(function (response) { return response.json(); })
        .then(function (result) {
          var ok = Boolean(result && !result.error);
          done(ok);
          // WooCommerce themes refresh the mini cart on this jQuery event
          if (ok && window.jQuery) window.jQuery(document.body).trigger("added_to_cart", [result.fragments, result.cart_hash]);
        })
        .catch(function () { done(false); });
    } else {
      done(false);
    }
  }

  function cartPage() {
    if (platform() === "shopify") return shopRoot() + "cart";
    var params = window.wc_add_to_cart_params;
    return (params && params.cart_url) || "/cart/";
  }

  // A store's own "add to cart" link (any platform): opened in this page, only if it is on this same site
  function openStoreLink(url) {
    try {
      var target = new URL(url, location.href);
      var host = function (h) { return h.replace(/^www\./, ""); };
      if (/^https?:$/.test(target.protocol) && host(target.hostname) === host(location.hostname)) {
        location.href = target.href;
      }
    } catch (e) { /* not a link */ }
  }

  // Messages from the chat iframe: its look, "close" from its header button, and the store's cart
  window.addEventListener("message", function (e) {
    if (e.origin !== origin || e.source !== frame.contentWindow) return;
    var data = e.data || {};
    if (data.source !== "nova-chat") return;
    if (data.type === "config") {
      // The business's plan has no chat on a website (WhatsApp / Instagram / Messenger only): no button
      if (data.siteChat === false) {
        launcher.remove();
        frame.remove();
        return;
      }
      config = data;
      launcher.style.display = "grid"; // show the button only once we know the business exists
      render();
      clearTimeout(teaserTimer);
      if (data.teaser && !teaserWasSeen()) teaserTimer = setTimeout(showTeaser, 4000);
      // Tell the chat which store this page is (then its cards can add to the cart)
      answerChat({ type: "site", platform: platform(), host: location.hostname });
    } else if (data.type === "close") {
      setOpen(false);
    } else if (data.type === "add-to-cart") {
      addToCart(data);
    } else if (data.type === "open-cart" && platform()) {
      location.href = cartPage();
    } else if (data.type === "open-store-link" && typeof data.url === "string") {
      openStoreLink(data.url);
    }
  });

  document.body.appendChild(frame);
  document.body.appendChild(launcher);
})();
