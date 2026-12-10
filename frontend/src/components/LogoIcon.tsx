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

      {/* Left/Top-Outer S-ribbon ending at bottom-left signal tip */}
      <path
        d="M 64 16 H 44 C 35 16 28 23 26 35 C 25 42 26 46 33 50 L 54 60 L 46 71 L 33 64 L 18 84"
        stroke="url(#logo-signal-gradient)"
        strokeWidth="7.5"
        strokeLinecap="butt"
        strokeLinejoin="miter"
        strokeMiterlimit="4"
      />

      {/* Top-Right signal tip weaving into Right/Bottom-Outer S-ribbon */}
      <path
        d="M 78 16 L 66 34 L 51 27 H 42 C 38 27 36 31 37 35 C 38 38 41 40 46 42 L 66 52 C 72 55 73 61 68 69 L 60 80 C 57 83 53 84 46 84 H 34"
        stroke="url(#logo-signal-gradient)"
        strokeWidth="7.5"
        strokeLinecap="butt"
        strokeLinejoin="miter"
        strokeMiterlimit="4"
      />
    </svg>
  );
}
