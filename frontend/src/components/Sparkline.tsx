import { useId } from "react";

interface SparklineProps {
  values?: number[];
  positive: boolean;
  height?: number;
  width?: number;
}

export function Sparkline({
  values,
  positive,
  height = 44,
  width = 160,
}: SparklineProps) {
  const rawId = useId();
  const gradId = `spark-grad-${rawId.replace(/:/g, "")}`;

  if (!values || values.length < 2) {
    return null;
  }

  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const padX = 4;
  const padY = 6;
  const innerW = width - padX * 2;
  const innerH = height - padY * 2;

  const coords = values.map((v, idx) => {
    const x = padX + (idx / (values.length - 1)) * innerW;
    const y = padY + innerH - ((v - min) / span) * innerH;
    return { x, y };
  });

  const linePoints = coords.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(" ");
  const first = coords[0];
  const last = coords[coords.length - 1];
  const areaPath = `M ${first.x.toFixed(1)} ${(height - padY).toFixed(1)} L ${coords
    .map((p) => `${p.x.toFixed(1)} ${p.y.toFixed(1)}`)
    .join(" L ")} L ${last.x.toFixed(1)} ${(height - padY).toFixed(1)} Z`;

  const stroke = positive ? "var(--emerald)" : "var(--rose)";

  return (
    <svg
      viewBox={`0 0 ${width} ${height}`}
      style={{ width: `${width}px`, height: `${height}px`, display: "block", overflow: "visible" }}
      role="img"
      aria-label={`30-session price sparkline (${positive ? "up" : "down"})`}
    >
      <defs>
        <linearGradient id={gradId} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={stroke} stopOpacity="0.32" />
          <stop offset="100%" stopColor={stroke} stopOpacity="0.0" />
        </linearGradient>
      </defs>
      <path d={areaPath} fill={`url(#${gradId})`} />
      <polyline
        fill="none"
        stroke={stroke}
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
        points={linePoints}
      />
      <circle cx={last.x} cy={last.y} r="4.5" fill={stroke} fillOpacity="0.28" />
      <circle cx={last.x} cy={last.y} r="2.4" fill={stroke} />
    </svg>
  );
}
