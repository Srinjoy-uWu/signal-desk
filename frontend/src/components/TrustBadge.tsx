interface TrustBadgeProps {
  label: string;
}

export function TrustBadge({ label }: TrustBadgeProps) {
  let bg = "#eef2f7";
  let color = "#334155";
  if (
    label === "VERIFIED_MARKET_DATA" ||
    label === "VERIFIED" ||
    label === "CORROBORATED" ||
    label === "SUPPORTED" ||
    label === "fresh"
  ) {
    bg = "#dcfce7";
    color = "#166534";
  } else if (
    label === "UNSUPPORTED" ||
    label === "FIXTURE" ||
    label === "unavailable" ||
    label === "UNABLE_TO_CHECK"
  ) {
    bg = "#fee2e2";
    color = "#991b1b";
  } else if (
    label === "UNTRUSTED_SANITIZED" ||
    label === "UNVERIFIED" ||
    label === "stale"
  ) {
    bg = "#fef3c7";
    color = "#78350f";
  }
  return (
    <span className="badge" style={{ background: bg, color }}>
      {label}
    </span>
  );
}
