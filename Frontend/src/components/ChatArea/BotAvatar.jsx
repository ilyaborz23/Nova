// The business's icon, or the default one: a smiling chat bubble
export default function BotAvatar({ src, size = 36, className = "" }) {
  if (src) {
    return <img className={`BotAvatar ${className}`} src={src} width={size} height={size} alt="" />;
  }
  return <DefaultBotIcon size={size} className={className} />;
}

export function DefaultBotIcon({ size = 36, className = "" }) {
  return (
    <svg className={`BotAvatar ${className}`} width={size} height={size} viewBox="0 0 40 40" aria-hidden="true">
      <path
        d="M20 6c-8 0-14 5.6-14 12.6 0 3.9 1.9 7.4 4.9 9.7L10 34l6.2-3.1c1.2.3 2.5.4 3.8.4 8 0 14-5.6 14-12.7S28 6 20 6Z"
        fill="#fff"
      />
      <circle cx="15" cy="17" r="1.9" fill="currentColor" />
      <circle cx="25" cy="17" r="1.9" fill="currentColor" />
      <path d="M14.5 21.5c1.4 2 3.3 3 5.5 3s4.1-1 5.5-3" fill="none" stroke="currentColor" strokeWidth="2"
            strokeLinecap="round" />
    </svg>
  );
}
