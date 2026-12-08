/*
 * Nova chat widget. Add to any site, before </body>:
 *   <script src="https://YOUR-NOVA-HOST/widget.js" data-business="your-chat-address" defer></script>
 *
 * It adds a round chat button in the business's color and icon. A click opens the chat
 * (an iframe of the Nova app) above it, in the bottom corner. Optional attributes:
 *   data-position="left"   button on the bottom left (otherwise the side chosen in the Nova dashboard)
 *   data-theme="dark"      the chat's dark (or "light") style, e.g. to match the site's own dark mode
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
    "padding:0;border:none;border-radius:50%;cursor:pointer;display:none;place-items:center;overflow:hidden;" +
    "background:var(--nova-brand,#6d4aff);box-shadow:0 10px 28px rgba(30,20,80,.35);" +
    "transition:transform .2s ease,box-shadow .2s ease;animation:nova-pop .35s ease-out}" +
    "#nova-launcher:hover{transform:scale(1.07);box-shadow:0 14px 34px rgba(30,20,80,.42)}" +
    "#nova-launcher:focus-visible{outline:3px solid #fff;outline-offset:2px}" +
    "#nova-launcher img{width:100%;height:100%;object-fit:cover;display:block}" +
    "#nova-launcher.nova-open img{display:none}" +
    "@keyframes nova-pop{from{transform:scale(.4);opacity:0}to{transform:scale(1);opacity:1}}" +
    "#nova-launcher.nova-right,#nova-frame.nova-right{right:20px}" +
    "#nova-launcher.nova-left,#nova-frame.nova-left{left:20px}" +
    "#nova-frame.nova-right{transform-origin:bottom right}#nova-frame.nova-left{transform-origin:bottom left}" +
    "#nova-frame{position:fixed;bottom:96px;z-index:2147483647;width:390px;height:620px;" +
    "max-width:calc(100vw - 40px);max-height:calc(100vh - 120px);border:none;border-radius:20px;background:#f6f6fb;" +
    "box-shadow:0 18px 50px rgba(30,20,80,.28);opacity:0;visibility:hidden;pointer-events:none;" +
    "transform:translateY(16px) scale(.97);" +
    "transition:opacity .22s ease,transform .22s ease,visibility 0s linear .22s}" +
    "#nova-frame.nova-open{opacity:1;visibility:visible;pointer-events:auto;transform:none;" +
    "transition:opacity .22s ease,transform .22s ease}" +
    // Phones: the chat takes the whole screen; its own header has the close button
    "@media (max-width:520px){#nova-frame,#nova-frame.nova-left,#nova-frame.nova-right{inset:0;width:100%;height:100%;max-width:none;max-height:none;border-radius:0}" +
    "#nova-launcher.nova-open{display:none !important}}";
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

  function render() {
    var color = (config && config.color) || "#6d4aff";
    var side = fixedSide || (config && config.position);
    side = side === "left" ? "left" : "right";
    launcher.style.setProperty("--nova-brand", color);
    if (config && config.chatBg) frame.style.background = config.chatBg;
    ["left", "right"].forEach(function (s) {
      launcher.classList.toggle("nova-" + s, s === side);
      frame.classList.toggle("nova-" + s, s === side);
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
    var label = isOpen ? "Close chat" : "Chat with " + ((config && config.name) || "us");
    launcher.setAttribute("aria-label", label);
    launcher.title = label;
  }

  function setOpen(open) {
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

  // Messages from the chat iframe: its look, and "close" from its header button
  window.addEventListener("message", function (e) {
    if (e.origin !== origin || e.source !== frame.contentWindow) return;
    var data = e.data || {};
    if (data.source !== "nova-chat") return;
    if (data.type === "config") {
      config = data;
      launcher.style.display = "grid"; // show the button only once we know the business exists
      render();
    } else if (data.type === "close") {
      setOpen(false);
    }
  });

  document.body.appendChild(frame);
  document.body.appendChild(launcher);
})();
