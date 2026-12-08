// Other parts of the site (e.g. the footer) open the accessibility menu with this event
export const OPEN_EVENT = "nova-a11y-open";

export function openAccessibilityMenu() {
  window.dispatchEvent(new Event(OPEN_EVENT));
}
