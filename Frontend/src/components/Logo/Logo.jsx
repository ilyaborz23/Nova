import { useId } from "react";
import "./Logo.css";

// Nova logo: an 8-ray star inside a tilted orbit ring
export default function Logo({ size = 32, animated = false, className = "" }) {
  const id = useId();
  return (
    <svg
      className={`Logo ${animated ? "animated" : ""} ${className}`}
      width={size}
      height={size}
      viewBox="0 0 40 40"
      aria-hidden="true"
    >
      <defs>
        <linearGradient id={`${id}g`} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#4285f4" />
          <stop offset="0.5" stopColor="#9b72cb" />
          <stop offset="1" stopColor="#d96570" />
        </linearGradient>
        <radialGradient id={`${id}core`}>
          <stop offset="0" stopColor="#fff" />
          <stop offset="1" stopColor="#fff" stopOpacity="0" />
        </radialGradient>
      </defs>

      {/* orbit ring */}
      <ellipse
        cx="20" cy="20" rx="18" ry="7"
        transform="rotate(-28 20 20)"
        fill="none"
        stroke={`url(#${id}g)`}
        strokeWidth="1.6"
        opacity="0.75"
      />

      <g className="star">
        {/* small diagonal rays */}
        <path
          d="M20 9 Q21.3 18.7 31 20 Q21.3 21.3 20 31 Q18.7 21.3 9 20 Q18.7 18.7 20 9Z"
          transform="rotate(45 20 20)"
          fill={`url(#${id}g)`}
          opacity="0.55"
        />
        {/* main rays */}
        <path
          d="M20 2 Q21.8 18.2 38 20 Q21.8 21.8 20 38 Q18.2 21.8 2 20 Q18.2 18.2 20 2Z"
          fill={`url(#${id}g)`}
        />
      </g>

      {/* glowing core */}
      <circle cx="20" cy="20" r="5" fill={`url(#${id}core)`} />
      <circle cx="20" cy="20" r="1.8" fill="#fff" />
    </svg>
  );
}
