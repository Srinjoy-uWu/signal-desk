interface TrustBadgeProps {
  label: string;
}

export function TrustBadge({ label }: TrustBadgeProps) {
  let variantClass = "";
  if (
    label === "VERIFIED_MARKET_DATA" ||
    label === "VERIFIED" ||
    label === "CORROBORATED" ||
    label === "SUPPORTED" ||
    label === "fresh"
  ) {
    variantClass = "badge-ok";
  } else if (
    label === "UNSUPPORTED" ||
    label === "FIXTURE" ||
    label === "unavailable" ||
    label === "UNABLE_TO_CHECK"
  ) {
    variantClass = "badge-rose";
  } else if (
    label === "UNTRUSTED_SANITIZED" ||
    label === "UNVERIFIED" ||
    label === "stale"
  ) {
    variantClass = "badge-warn";
  }
  return <span className={`badge ${variantClass}`}>{label}</span>;
}
