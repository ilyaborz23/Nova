// The chat's colors and shape, chosen by the business. Text colors are not chosen:
// they follow the background (dark text on light colors, white on dark), so the chat always reads well.

export const DEFAULT_THEME = { chat_bg: "#f6f6fb", bubble: "#ffffff", radius: "round", position: "right" };

// Ready sets the owner can start from
export const THEME_PRESETS = {
  light: { chat_bg: "#f6f6fb", bubble: "#ffffff" },
  dark: { chat_bg: "#18181b", bubble: "#27272a" },
};

const RADII = { round: 16, medium: 10, square: 4 };
const DARK_TEXT = "#1f1f24";
const LIGHT_TEXT = "#ffffff";

function luminance(hex) {
  const value = /^#[0-9a-f]{6}$/i.test(hex || "") ? hex : "#ffffff";
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(value.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

// Dark or white text, whichever reads better on `background`
export function textOn(background) {
  return contrast(background, DARK_TEXT) >= contrast(background, LIGHT_TEXT) ? DARK_TEXT : LIGHT_TEXT;
}

// On the main color (buttons, header, the customer's messages: short bold text) white is preferred
// while it is still readable (contrast 3:1); light colors like yellow get dark text
function textOnBrand(brand) {
  return contrast(brand, LIGHT_TEXT) >= 3 ? LIGHT_TEXT : DARK_TEXT;
}

// CSS variables for the chat window (and its preview in the dashboard)
export function themeVars(brand, theme) {
  const t = { ...DEFAULT_THEME, ...(theme || {}) };
  const text = textOn(t.chat_bg);
  const bubbleText = textOn(t.bubble);
  const radius = RADII[t.radius] ?? RADII.round;
  return {
    "--brand": brand,
    "--on-brand": textOnBrand(brand),
    "--chat-bg": t.chat_bg,
    "--chat-text": text,
    "--bubble": t.bubble,
    "--bubble-text": bubbleText,
    "--muted": `color-mix(in srgb, ${text}, ${t.chat_bg} 45%)`,
    "--bubble-muted": `color-mix(in srgb, ${bubbleText}, ${t.bubble} 45%)`,
    "--line": `color-mix(in srgb, ${bubbleText}, ${t.bubble} 88%)`,
    "--radius": `${radius}px`,
    "--radius-small": `${Math.max(2, Math.round(radius / 4))}px`,
    // fully round input and send button only with the round style
    "--radius-pill": t.radius === "round" ? "999px" : `${radius}px`,
  };
}
