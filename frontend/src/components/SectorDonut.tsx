interface SectorSlice {
  label: string;
  weight: number;
  color: string;
}

interface SectorDonutProps {
  slices: SectorSlice[];
  centerLabel: string;
  centerValue: string;
}

const PALETTE = [
  "#3b82f6",
  "#00c896",
  "#f59e0b",
  "#a855f7",
  "#ec4899",
  "#06b6d4",
  "#64748b",
];

export function sectorColor(index: number, label: string): string {
  if (label === "CASH") return "#475569";
  if (label === "Financials") return "#3b82f6";
  return PALETTE[index % PALETTE.length];
}

export function SectorDonut({
  slices,
  centerLabel,
  centerValue,
}: SectorDonutProps) {
  const nonZero = slices.filter((s) => s.weight > 0.0005);
  const total = nonZero.reduce((acc, s) => acc + s.weight, 0) || 1;
  const radius = 44;
  const circumference = 2 * Math.PI * radius;

  let offsetAcc = 0;

  return (
    <div style={{ display: "flex", alignItems: "center", gap: "1.1rem", flexWrap: "wrap" }}>
      <svg
        width="120"
        height="120"
        viewBox="0 0 120 120"
        role="img"
        aria-label="Portfolio sector allocation donut chart"
      >
        <circle
          cx="60"
          cy="60"
          r={radius}
          fill="none"
          stroke="var(--surface-alt)"
          strokeWidth="14"
        />
        {nonZero.map((s) => {
          const frac = s.weight / total;
          const dash = frac * circumference;
          const gap = circumference - dash;
          const dashOffset = -offsetAcc;
          offsetAcc += dash;
          return (
            <circle
              key={s.label}
              cx="60"
              cy="60"
              r={radius}
              fill="none"
              stroke={s.color}
              strokeWidth="14"
              strokeDasharray={`${dash} ${gap}`}
              strokeDashoffset={dashOffset}
              transform="rotate(-90 60 60)"
            />
          );
        })}
        <text
          x="60"
          y="55"
          textAnchor="middle"
          fill="var(--muted)"
          fontSize="9.5"
          fontWeight="600"
        >
          {centerLabel}
        </text>
        <text
          x="60"
          y="71"
          textAnchor="middle"
          fill="var(--text)"
          fontSize="13"
          fontWeight="700"
          style={{ fontFamily: "var(--font-mono)" }}
        >
          {centerValue}
        </text>
      </svg>

      <div style={{ display: "grid", gap: "0.32rem", minWidth: "150px", flex: 1 }}>
        {nonZero.map((s) => (
          <div
            key={s.label}
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              gap: "0.5rem",
              fontSize: "0.82rem",
            }}
          >
            <span style={{ display: "inline-flex", alignItems: "center", gap: "0.4rem" }}>
              <span
                style={{
                  width: "9px",
                  height: "9px",
                  borderRadius: "2px",
                  background: s.color,
                  display: "inline-block",
                }}
              />
              <span>{s.label}</span>
            </span>
            <strong className="num">{(s.weight * 100).toFixed(1)}%</strong>
          </div>
        ))}
      </div>
    </div>
  );
}
