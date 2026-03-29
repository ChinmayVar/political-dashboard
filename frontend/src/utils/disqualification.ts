import type { DisqualifierCheck } from "../types";

type Indicator = {
  icon: string;
  label: string;
};

const REASON_PATTERNS: Array<{ pattern: RegExp; indicator: Indicator }> = [
  { pattern: /health|medicare|healthcare|single[- ]payer|universal healthcare/i, indicator: { icon: "🏥", label: "Healthcare disqualifier" } },
  { pattern: /abortion|reproductive/i, indicator: { icon: "⚕️", label: "Abortion rights disqualifier" } },
  { pattern: /voting rights|voting|ballot|election/i, indicator: { icon: "🗳️", label: "Voting rights disqualifier" } },
  { pattern: /same-sex marriage|marriage equality|lgbt marriage/i, indicator: { icon: "💍", label: "Marriage equality disqualifier" } },
  { pattern: /trans rights|transgender|gender-affirming|gender affirming/i, indicator: { icon: "⚧️", label: "Trans rights disqualifier" } },
  { pattern: /party|democrat|independent|republican|affiliation/i, indicator: { icon: "🏛️", label: "Party affiliation disqualifier" } },
];

export type DisqualificationReason = {
  icon: string;
  label: string;
  plainText: string;
};

function inferIndicator(text: string): Indicator {
  for (const entry of REASON_PATTERNS) {
    if (entry.pattern.test(text)) {
      return entry.indicator;
    }
  }
  return { icon: "⚠️", label: "Disqualification reason" };
}

export function getFailedDisqualifierReasons(
  checks: DisqualifierCheck[] = [],
  fallbackReasons: string[] = [],
): DisqualificationReason[] {
  const entries = checks.filter((check) => !check.passed).map((check) => {
    const plainText = check.evidence
      ? `${check.disqualifier_name}: ${check.evidence}`
      : check.disqualifier_name;
    const indicator = inferIndicator(plainText);
    return {
      icon: indicator.icon,
      label: indicator.label,
      plainText,
    };
  });

  if (entries.length > 0) {
    return entries;
  }

  return fallbackReasons.map((reason) => {
    const indicator = inferIndicator(reason);
    return {
      icon: indicator.icon,
      label: indicator.label,
      plainText: reason,
    };
  });
}
