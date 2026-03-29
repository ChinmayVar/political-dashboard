import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { getMember } from "../api/client";
import { GradeBadge } from "../components/GradeBadge";
import { LoadingSpinner } from "../components/LoadingSpinner";
import type { MemberDetail, PolicyScore } from "../types";

function PositionBadge({ position }: { position: PolicyScore["position"] }) {
  if (position === "supports")
    return <span className="text-xs font-medium text-emerald-400">Supports</span>;
  if (position === "opposes")
    return <span className="text-xs font-medium text-red-400">Opposes</span>;
  return <span className="text-xs font-medium text-gray-500">No evidence</span>;
}

function ConfidenceDot({ confidence }: { confidence: string }) {
  const colors: Record<string, string> = {
    high: "bg-emerald-500",
    medium: "bg-yellow-500",
    low: "bg-gray-500",
  };
  return (
    <span className={`inline-block w-2 h-2 rounded-full ${colors[confidence] ?? "bg-gray-500"}`} title={confidence} />
  );
}

export function MemberProfile() {
  const { id } = useParams<{ id: string }>();
  const [member, setMember] = useState<MemberDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedPolicy, setExpandedPolicy] = useState<number | null>(null);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    getMember(id)
      .then(setMember)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoading(false));
  }, [id]);

  if (loading) return <LoadingSpinner />;
  if (error || !member)
    return (
      <div className="text-center py-16 text-gray-400">
        <p>{error ?? "Member not found"}</p>
        <Link to="/rankings" className="mt-4 inline-block text-blue-400 hover:underline">
          ← Back to Rankings
        </Link>
      </div>
    );

  const score = member.score;

  return (
    <div className="max-w-4xl mx-auto">
      <Link to="/rankings" className="text-sm text-blue-400 hover:underline mb-4 inline-block">
        ← Rankings
      </Link>

      {/* Header */}
      <div className="bg-gray-800 rounded-xl border border-gray-700 p-6 mb-5 flex flex-col sm:flex-row gap-4">
        {member.photo_url ? (
          <img
            src={member.photo_url}
            alt={`${member.first_name} ${member.last_name}`}
            className="w-20 h-20 rounded-full object-cover bg-gray-700"
          />
        ) : (
          <div className="w-20 h-20 rounded-full bg-gray-700 flex items-center justify-center text-2xl text-gray-400">
            {member.first_name[0]}{member.last_name[0]}
          </div>
        )}
        <div className="flex-1">
          <div className="flex flex-wrap items-start gap-3">
            <h1 className="text-2xl font-bold text-white">
              {member.first_name} {member.last_name}
            </h1>
            {score && (
              <GradeBadge grade={score.grade} disqualified={score.disqualified} size="lg" />
            )}
          </div>
          <p className="text-gray-400 mt-1 capitalize">
            {member.chamber} · {member.state}
            {member.district && ` · District ${member.district}`}
            {member.congress_start_year && ` · Since ${member.congress_start_year}`}
          </p>
          {score && (
            <p className="text-gray-300 mt-2 text-sm">
              Economic score: <span className="font-semibold text-white">{score.economic_score}</span>
              {" "}· Confidence: <span className="font-medium">{score.overall_confidence}</span>
            </p>
          )}
          {member.website && (
            <a
              href={member.website}
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs text-blue-400 hover:underline mt-1 inline-block"
            >
              Official website ↗
            </a>
          )}
        </div>
      </div>

      {/* Disqualifier warning */}
      {score?.disqualified && (
        <div className="bg-red-950 border border-red-700 rounded-xl p-4 mb-5">
          <p className="font-semibold text-red-300 flex items-center gap-2">
            ❌ Social baseline disqualification
          </p>
          {score.disqualifier_reasons.length > 0 && (
            <ul className="mt-2 text-sm text-red-400 list-disc list-inside space-y-1">
              {score.disqualifier_reasons.map((r, i) => <li key={i}>{r}</li>)}
            </ul>
          )}
          <p className="mt-2 text-xs text-red-500">
            Economic score is shown but this member is outside the target population.
          </p>
        </div>
      )}

      {/* No data yet */}
      {member.policy_scores.length === 0 && (
        <div className="bg-gray-800 rounded-xl border border-gray-700 p-8 text-center text-gray-500">
          <p className="text-lg mb-2">No policy scores yet</p>
          <p className="text-sm">Run the grading pipeline (Step 4) to populate this profile.</p>
        </div>
      )}

      {/* Policy breakdown */}
      {member.policy_scores.length > 0 && (
        <div className="bg-gray-800 rounded-xl border border-gray-700 overflow-hidden">
          <div className="px-5 py-3 border-b border-gray-700">
            <h2 className="font-semibold text-white">Policy Breakdown</h2>
          </div>
          <table className="w-full text-sm">
            <thead className="bg-gray-900 text-gray-500 text-xs uppercase">
              <tr>
                <th className="px-4 py-2 text-left">#</th>
                <th className="px-4 py-2 text-left">Policy</th>
                <th className="px-4 py-2 text-center">Position</th>
                <th className="px-4 py-2 text-right">Score</th>
                <th className="px-4 py-2 text-center">Conf.</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-700/50">
              {member.policy_scores.map((ps) => (
                <>
                  <tr
                    key={ps.policy_id}
                    className="hover:bg-gray-700/30 cursor-pointer"
                    onClick={() =>
                      setExpandedPolicy(expandedPolicy === ps.policy_id ? null : ps.policy_id)
                    }
                  >
                    <td className="px-4 py-3 text-gray-500">{ps.policy_id}</td>
                    <td className="px-4 py-3 font-medium text-gray-200">{ps.policy_name}</td>
                    <td className="px-4 py-3 text-center">
                      <PositionBadge position={ps.position} />
                    </td>
                    <td className="px-4 py-3 text-right font-semibold">
                      <span
                        className={
                          ps.score > 0
                            ? "text-emerald-400"
                            : ps.score < 0
                            ? "text-red-400"
                            : "text-gray-500"
                        }
                      >
                        {ps.score > 0 ? `+${ps.score}` : ps.score}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-center">
                      <div className="flex justify-center">
                        <ConfidenceDot confidence={ps.confidence} />
                      </div>
                    </td>
                  </tr>
                  {expandedPolicy === ps.policy_id && (
                    <tr key={`${ps.policy_id}-detail`} className="bg-gray-900/60">
                      <td colSpan={5} className="px-6 py-4">
                        {ps.evidence && (
                          <p className="text-sm text-gray-300 mb-2">
                            <span className="font-medium text-gray-400">Evidence: </span>
                            {ps.evidence}
                          </p>
                        )}
                        {ps.sources.length > 0 && (
                          <div className="text-xs text-gray-500">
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
                          </div>
                        )}
                        {!ps.evidence && ps.sources.length === 0 && (
                          <p className="text-xs text-gray-600">No evidence recorded.</p>
                        )}
                      </td>
                    </tr>
                  )}
                </>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
