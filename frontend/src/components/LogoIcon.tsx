interface LogoIconProps {
  className?: string;
  size?: number;
}

export function LogoIcon({ className = "", size = 32 }: LogoIconProps) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 100 100"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={`logo-signal-svg ${className}`.trim()}
      role="img"
      aria-label="SIGNAL DESK Logo"
    >
      <defs>
        <linearGradient
          id="logo-signal-gradient"
          x1="0%"
          y1="100%"
          x2="100%"
          y2="0%"
        >
          <stop offset="0%" stopColor="#2563EB" />
          <stop offset="50%" stopColor="#00D2FF" />
          <stop offset="100%" stopColor="#00C896" />
        </linearGradient>
      </defs>

      {/* Outer geometric S-ribbon */}
      <path
        d="M 65 18 H 43 C 33 18 28 24 26 33 L 23 44 C 21 50 24 55 31 58 L 57 70 C 61 72 62 76 59 80 C 56 83 51 84 44 84 H 36"
        stroke="url(#logo-signal-gradient)"
        strokeWidth="8.5"
        strokeLinecap="butt"
        strokeLinejoin="miter"
        strokeMiterlimit="4"
      />

      {/* Interlocking upward signal waveform */}
      <path
        d="M 22 84 L 36 62 L 48 68 L 57 54 L 35 43 L 43 30 H 58 L 71 18"
        stroke="url(#logo-signal-gradient)"
        strokeWidth="8.5"
        strokeLinecap="butt"
        strokeLinejoin="miter"
        strokeMiterlimit="4"
      />
    </svg>
  );
}
