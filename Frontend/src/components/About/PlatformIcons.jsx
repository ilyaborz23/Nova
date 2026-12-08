// Small marks of the platforms Nova works with, for the home page's "connects to" section.
// Simplified drawings in each platform's color, only to say "works with ..." (Nova is not affiliated with them).

export function WordPressIcon() {
  return (
    <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
      <circle cx="16" cy="16" r="14" fill="none" stroke="#21759b" strokeWidth="2.2" />
      <text x="16" y="21.5" textAnchor="middle" fontFamily="Georgia, 'Times New Roman', serif" fontSize="16"
            fontWeight="700" fill="#21759b">W</text>
    </svg>
  );
}

export function WixIcon() {
  return (
    <svg width="36" height="30" viewBox="0 0 40 32" aria-hidden="true">
      <text x="20" y="21" textAnchor="middle" fontFamily="Arial, Helvetica, sans-serif" fontSize="14"
            fontWeight="900" letterSpacing="-0.5" fill="currentColor">WiX</text>
    </svg>
  );
}

export function ShopifyIcon() {
  return (
    <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
      <path d="M8 10h16l-1.6 17.5a1.6 1.6 0 0 1-1.6 1.5H11.2a1.6 1.6 0 0 1-1.6-1.5z" fill="#95bf47" />
      <path d="M12 12V9a4 4 0 0 1 8 0v3" fill="none" stroke="#5e8e3e" strokeWidth="2" strokeLinecap="round" />
      <text x="16" y="25" textAnchor="middle" fontFamily="Arial, Helvetica, sans-serif" fontSize="12"
            fontWeight="900" fill="#fff">S</text>
    </svg>
  );
}

export function CalendarIcon() {
  return (
    <svg width="30" height="30" viewBox="0 0 32 32" aria-hidden="true">
      <rect x="4" y="5" width="24" height="23" rx="4" fill="#fff" stroke="#4285f4" strokeWidth="2" />
      <path d="M4 9a4 4 0 0 1 4-4h16a4 4 0 0 1 4 4v3H4z" fill="#4285f4" />
      <text x="16" y="24.5" textAnchor="middle" fontFamily="Arial, Helvetica, sans-serif" fontSize="10.5"
            fontWeight="800" fill="#1a73e8">31</text>
    </svg>
  );
}

// "Any CRM": a lead card going out on a webhook
export function CrmIcon() {
  return (
    <svg width="30" height="30" viewBox="0 0 32 32" fill="none" stroke="url(#crm-g)" strokeWidth="2.2"
         strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <defs>
        <linearGradient id="crm-g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#4285f4" /><stop offset="0.5" stopColor="#9b72cb" /><stop offset="1" stopColor="#d96570" />
        </linearGradient>
      </defs>
      <rect x="4" y="7" width="15" height="18" rx="3" />
      <path d="M8 12h7M8 16h7M8 20h4" />
      <path d="M22 16h7M25 12l4 4-4 4" />
    </svg>
  );
}
