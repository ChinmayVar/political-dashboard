import { Fragment, useEffect, useRef, useState } from "react";
import { getMember } from "../api/client";
import { DisqualificationIndicator } from "./DisqualificationIndicator";
import { GradeBadge } from "./GradeBadge";
import { LoadingSpinner } from "./LoadingSpinner";
import { MemberPhoto } from "./MemberPhoto";
import type { MemberDetail, PolicyScore } from "../types";

interface MemberProfileModalProps {
  memberId: string;
  onClose: () => void;
}

function PositionBadge({ position }: { position: PolicyScore["position"] }) {
  if (position === "supports")
    return <span className="text-xs font-medium text-emerald-400">Supports</span>;
  if (position === "opposes")
    return <span className="text-xs font-medium text-red-400">Opposes</span>;
  if (position === "mixed")
    return <span className="text-xs font-medium text-amber-300">Mixed / proposal-specific</span>;
  if (position === "proposal_specific")
    return <span className="text-xs font-medium text-sky-300">Mixed / proposal-specific</span>;
  return <span className="text-xs font-medium text-gray-500">Insufficient evidence</span>;
}

function ConfidenceDot({ confidence }: { confidence: string }) {
  const colors: Record<string, string> = {
    high: "bg-emerald-500",
    medium: "bg-yellow-500",
    low: "bg-gray-500",
  };
  return (
    <span
      className={`inline-block w-2 h-2 rounded-full ${colors[confidence] ?? "bg-gray-500"}`}
      title={confidence}
    />
  );
}

function EvidenceSourceBadge({ source }: { source: PolicyScore["evidence_source"] }) {
  const classes: Record<PolicyScore["evidence_source"], string> = {
    bill_vote: "bg-sky-500/15 text-sky-300 border-sky-500/30",
    sponsorship: "bg-fuchsia-500/15 text-fuchsia-300 border-fuchsia-500/30",
    cosponsorship: "bg-violet-500/15 text-violet-300 border-violet-500/30",
    web_search: "bg-amber-500/15 text-amber-300 border-amber-500/30",
    news_report: "bg-orange-500/15 text-orange-300 border-orange-500/30",
    floor_statement: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
    official_statement: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
    issue_organization: "bg-teal-500/15 text-teal-300 border-teal-500/30",
    no_evidence: "bg-gray-500/15 text-gray-400 border-gray-500/30",
  };

  return (
    <span className={`inline-flex rounded-full border px-2 py-0.5 text-[11px] font-medium ${classes[source]}`}>
      {source}
    </span>
  );
}

function StanceChip({ label, stance }: { label: string; stance: PolicyScore["issue_stance"] }) {
  const tone =
    stance === "supports"
      ? "bg-emerald-500/10 text-emerald-300 border-emerald-500/20"
      : stance === "opposes"
      ? "bg-red-500/10 text-red-300 border-red-500/20"
      : stance === "mixed"
      ? "bg-amber-500/10 text-amber-300 border-amber-500/20"
      : stance === "proposal_specific"
      ? "bg-sky-500/10 text-sky-300 border-sky-500/20"
      : "bg-gray-500/10 text-gray-400 border-gray-500/20";
  const text = stance.replace("_", " ");
  return <span className={`inline-flex rounded-full border px-2 py-0.5 text-[11px] ${tone}`}>{label}: {text}</span>;
}

function ScoreBar({ score, maxScore, minScore }: { score: number; maxScore: number; minScore: number }) {
  const range = maxScore - minScore;
  const pct = range > 0 ? ((score - minScore) / range) * 100 : 50;
  const isPositive = score > 0;
  const isNegative = score < 0;
  return (
    <div className="w-16 bg-gray-700 rounded-full h-1.5 overflow-hidden">
      <div
        className={`h-full rounded-full ${
          isPositive ? "bg-emerald-500" : isNegative ? "bg-red-500" : "bg-gray-500"
        }`}
        style={{ width: `${Math.max(2, pct)}%` }}
      />
    </div>
  );
}

export function MemberProfileModal({ memberId, onClose }: MemberProfileModalProps) {
  const [member, setMember] = useState<MemberDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedPolicy, setExpandedPolicy] = useState<number | null>(null);
  const backdropRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    getMember(memberId)
      .then(setMember)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [memberId]);

  // Close on Escape
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  // Prevent body scroll while open
  useEffect(() => {
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => { document.body.style.overflow = prev; };
  }, []);

  function handleBackdropClick(e: React.MouseEvent<HTMLDivElement>) {
    if (e.target === backdropRef.current) onClose();
  }

  const score = member?.score;
  const scored = member?.policy_scores.filter((ps) => !["no_evidence", "insufficient_evidence"].includes(ps.position)) ?? [];
  const totalScore = score?.economic_score ?? 0;

  return (
    <div
      ref={backdropRef}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4"
      onClick={handleBackdropClick}
    >
      <div
        className="relative bg-gray-900 border border-gray-700 rounded-2xl w-full max-w-2xl max-h-[90vh] flex flex-col shadow-2xl"
        role="dialog"
        aria-modal="true"
      >
        {/* Close button */}
        <button
          onClick={onClose}
          className="absolute top-4 right-4 z-10 text-gray-400 hover:text-white transition-colors w-8 h-8 flex items-center justify-center rounded-full hover:bg-gray-700"
          aria-label="Close"
        >
          ✕
        </button>

        {loading ? (
          <div className="flex items-center justify-center py-16">
            <LoadingSpinner />
          </div>
        ) : error || !member ? (
          <div className="p-8 text-center text-gray-400">
            <p>{error ?? "Member not found"}</p>
          </div>
        ) : (
          <div className="overflow-y-auto flex-1 rounded-2xl">
            {/* Header */}
            <div className="p-6 border-b border-gray-700/50">
              <div className="flex gap-4 items-start pr-8">
                <MemberPhoto
                  memberId={member.id}
                  firstName={member.first_name}
                  lastName={member.last_name}
                  photoUrl={member.photo_url}
                  photoUrlCandidates={member.photo_url_candidates}
                  className="w-16 h-16 rounded-full object-cover bg-gray-700 shrink-0"
                  fallbackClassName="w-16 h-16 rounded-full bg-gray-700 flex items-center justify-center text-xl text-gray-400 shrink-0"
                />
                <div className="flex-1 min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-xl font-bold text-white">
                      {member.first_name} {member.last_name}
                    </h2>
                    {score && (
                      <GradeBadge grade={score.grade} disqualified={score.disqualified} size="md" />
                    )}
                    {score && <DisqualificationIndicator score={score} checks={member.disqualifier_checks} compact />}
                  </div>
                  <p className="text-gray-400 text-sm mt-0.5 capitalize">
                    {member.chamber} · {member.state}
                    {member.district && ` · District ${member.district}`}
                    {member.congress_start_year && ` · Since ${member.congress_start_year}`}
                  </p>
                  {score && (
                    <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
                      <span className="text-gray-300">
                        Score:{" "}
                        <span
                          className={`font-semibold ${
                            totalScore > 0 ? "text-emerald-400" : totalScore < 0 ? "text-red-400" : "text-gray-300"
                          }`}
                        >
                          {totalScore > 0 ? `+${totalScore}` : totalScore}
                        </span>
                      </span>
                      <span className="text-gray-300">
                        Signals:{" "}
                        <span className="font-medium text-white">{scored.length}/20</span>
                      </span>
                      <span className="text-gray-300">
                        Confidence:{" "}
                        <span className="font-medium text-white">{score.overall_confidence}</span>
                      </span>
                    </div>
                  )}
                  {member.website && (
                    <a
                      href={member.website}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-xs text-blue-400 hover:underline mt-1.5 inline-block"
                    >
                      Official website ↗
                    </a>
                  )}
                </div>
              </div>

              {/* Disqualifier warning */}
              {score?.disqualified && (
                <div className="mt-4 rounded-xl border border-amber-500/20 bg-amber-500/10 px-4 py-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-semibold text-amber-100">Disqualification reasons</p>
                    <DisqualificationIndicator score={score} checks={member.disqualifier_checks} />
                  </div>
                  <p className="mt-1.5 text-xs text-amber-100/75">
                    This is descriptive, not a score override. The economic grade and score remain visible in the dashboard.
                  </p>
                </div>
              )}
            </div>

            {/* Policy breakdown */}
            {member.policy_scores.length === 0 ? (
              <div className="p-8 text-center text-gray-500">
                <p>No policy scores yet.</p>
                <p className="text-xs mt-1">Run the grading pipeline to populate this profile.</p>
              </div>
            ) : (
              <div>
                <div className="px-5 py-2.5 border-b border-gray-700/50 sticky top-0 bg-gray-900/95 backdrop-blur-sm z-10">
                  <h3 className="text-sm font-semibold text-gray-300 uppercase tracking-wide">
                    Policy Breakdown
                  </h3>
                </div>
                <table className="w-full text-sm">
                  <thead className="bg-gray-800/60 text-gray-500 text-xs uppercase">
                    <tr>
                      <th className="px-4 py-2 text-left w-8">#</th>
                      <th className="px-4 py-2 text-left">Policy</th>
                      <th className="px-4 py-2 text-center">Position</th>
                      <th className="px-4 py-2 text-right">Score</th>
                      <th className="px-4 py-2 text-center hidden sm:table-cell">Conf.</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-700/40">
                    {member.policy_scores.map((ps) => (
                      <Fragment key={ps.policy_id}>
                        <tr
                          className="hover:bg-gray-800/60 cursor-pointer transition-colors"
                          onClick={() =>
                            setExpandedPolicy(expandedPolicy === ps.policy_id ? null : ps.policy_id)
                          }
                        >
                          <td className="px-4 py-2.5 text-gray-600 text-xs">{ps.policy_id}</td>
                          <td className="px-4 py-2.5 text-gray-200 font-medium leading-tight">
                            {ps.policy_name}
                          </td>
                          <td className="px-4 py-2.5 text-center">
                            <PositionBadge position={ps.position} />
                          </td>
                          <td className="px-4 py-2.5 text-right">
                            <div className="flex items-center justify-end gap-2">
                              <ScoreBar
                                score={ps.score}
                                maxScore={ps.max_score}
                                minScore={ps.min_score}
                              />
                              <span
                                className={`font-semibold tabular-nums ${
                                  ps.score > 0
                                    ? "text-emerald-400"
                                    : ps.score < 0
                                    ? "text-red-400"
                                    : "text-gray-600"
                                }`}
                              >
                                {ps.score > 0 ? `+${ps.score}` : ps.score === 0 ? "—" : ps.score}
                              </span>
                            </div>
                          </td>
                          <td className="px-4 py-2.5 text-center hidden sm:table-cell">
                            <div className="flex justify-center">
                              <ConfidenceDot confidence={ps.confidence} />
                            </div>
                          </td>
                        </tr>
                        {expandedPolicy === ps.policy_id && (
                          <tr className="bg-gray-800/40">
                            <td colSpan={5} className="px-6 py-3">
                              <div className="mb-2 flex flex-wrap items-center gap-2">
                                <EvidenceSourceBadge source={ps.evidence_source} />
                                <StanceChip label="Issue" stance={ps.issue_stance} />
                                <StanceChip label="Proposal" stance={ps.proposal_stance} />
                                <span className="inline-flex items-center gap-1 rounded-full border border-gray-600 px-2 py-0.5 text-[11px] text-gray-300">
                                  <ConfidenceDot confidence={ps.confidence} />
                                  {ps.confidence}
                                </span>
                                <span className="text-xs text-gray-500">
                                  Range {ps.min_score} to +{ps.max_score}
                                </span>
                                {ps.source_date && (
                                  <span className="text-xs text-gray-500">{ps.source_date}</span>
                                )}
                              </div>
                              {ps.evidence ? (
                                <p className="text-xs text-gray-300 mb-1.5">
                                  <span className="text-gray-500 font-medium">Evidence: </span>
                                  {ps.evidence}
                                </p>
                              ) : null}
                              {ps.rationale && (
                                <p className="mb-1.5 text-xs text-gray-400">
                                  <span className="text-gray-500 font-medium">Why: </span>
                                  {ps.rationale}
                                </p>
                              )}
                              {ps.stance_details.has_contradiction && (
                                <p className="mb-1.5 text-xs text-amber-300">
                                  Conflicting evidence detected. The system is intentionally not collapsing this to a hard binary.
                                </p>
                              )}
                              {ps.stance_details.summary.map((line) => (
                                <p key={line} className="mb-1 text-[11px] text-gray-500">{line}</p>
                              ))}
                              {ps.evidence_items.length > 0 && (
                                <div className="mt-3 space-y-2">
                                  {ps.evidence_items.map((item, index) => (
                                    <div key={`${ps.policy_id}-${index}`} className="rounded-lg border border-gray-700/60 bg-gray-900/60 px-3 py-2">
                                      <div className="flex flex-wrap items-center gap-2 text-[11px]">
                                        <span className={item.direction === "support" ? "text-emerald-300" : "text-red-300"}>
                                          {item.direction}
                                        </span>
                                        <span className="text-gray-500">{item.evidence_type}</span>
                                        <span className="text-gray-500">{item.source_quality.replace("_", " ")}</span>
                                        <span className="text-gray-500">weight {item.weight.toFixed(1)}</span>
                                      </div>
                                      <p className="mt-1 text-xs text-gray-300">{item.summary}</p>
                                      {item.source_url && (
                                        <a
                                          href={item.source_url}
                                          target="_blank"
                                          rel="noopener noreferrer"
                                          className="mt-1 inline-block text-[11px] text-blue-400 hover:underline"
                                        >
                                          Open source
                                        </a>
                                      )}
                                    </div>
                                  ))}
                                </div>
                              )}
                              {ps.sources.length > 0 && (
                                <p className="text-xs text-gray-500">
                                  <span className="font-medium">Sources: </span>
                                  {ps.sources.map((s, i) => (
                                    <a
                                      key={i}
                                      href={s}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      className="text-blue-400 hover:underline mr-2"
                                    >
                                      [{i + 1}]
                                    </a>
                                  ))}
                                </p>
                              )}
                              {ps.source_url && (
                                <p className="mt-2">
                                  <a
                                    href={ps.source_url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="text-xs text-blue-400 hover:underline"
                                  >
                                    Open primary source
                                  </a>
                                </p>
                              )}
                              {!ps.evidence && ps.sources.length === 0 && (
                                <p className="text-xs text-gray-600">No evidence recorded.</p>
                              )}
                            </td>
                          </tr>
                        )}
                      </Fragment>
                    ))}
                  </tbody>
                </table>
                <div className="h-2" />
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
