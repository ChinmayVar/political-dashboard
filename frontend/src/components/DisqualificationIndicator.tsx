import type { DisqualifierCheck, MemberScore } from "../types";

const REASON_ICON_MAP: Record<string, { icon: string; label: string }> = {
  "Universal healthcare": { icon: "🏥", label: "Universal healthcare disqualification" },
  "Abortion rights": { icon: "⚕️", label: "Abortion rights disqualification" },
  "Voting rights": { icon: "🗳️", label: "Voting rights disqualification" },
  "Same-sex marriage": { icon: "💍", label: "Same-sex marriage disqualification" },
  "Trans rights": { icon: "⚧️", label: "Trans rights disqualification" },
  "Party affiliation": { icon: "🏛️", label: "Party affiliation disqualification" },
};

function reasonName(reason: string): string {
  return reason.split(" — ")[0].trim();
}

function uniqueReasonNames(reasons: string[]): string[] {
  return Array.from(new Set(reasons.map(reasonName)));
}

function checksToReasons(checks?: DisqualifierCheck[]): string[] {
  return (checks ?? [])
    .filter((check) => check.passed === false)
    .map((check) => check.evidence ? `${check.disqualifier_name} — ${check.evidence}` : check.disqualifier_name);
}

export function DisqualificationIndicator({
  reasons,
  score,
  checks,
  fallbackReasons = [],
  compact = false,
}: {
  reasons?: string[];
  score?: MemberScore | null;
  checks?: DisqualifierCheck[];
  fallbackReasons?: string[];
  compact?: boolean;
}) {
  const resolvedReasons = reasons
    ?? (checksToReasons(checks).length > 0
      ? checksToReasons(checks)
      : (score?.disqualified ? fallbackReasons : fallbackReasons));
  if (resolvedReasons.length === 0) {
    return compact ? <span className="text-gray-600">No</span> : null;
  }

  const names = uniqueReasonNames(resolvedReasons);
  const icons = names.map((name) => REASON_ICON_MAP[name] ?? { icon: "⚠️", label: `${name} disqualification` });
  const visible = compact ? icons.slice(0, 2) : icons;
  const tooltip = resolvedReasons.join("\n");

  return (
    <span
      className="inline-flex items-center gap-1 rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-1 text-xs text-amber-100"
      title={tooltip}
      aria-label={tooltip}
    >
      {visible.map((item) => (
        <span key={`${item.label}-${item.icon}`} aria-hidden="true">
          {item.icon}
        </span>
      ))}
      {!compact ? <span>{names.join(", ")}</span> : null}
      {compact && icons.length > visible.length ? <span className="text-[10px] text-amber-300">+{icons.length - visible.length}</span> : null}
    </span>
  );
}
