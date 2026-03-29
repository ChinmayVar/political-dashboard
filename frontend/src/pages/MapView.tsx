import { useEffect, useState } from "react";
import { getMapData, getMembers, getStats } from "../api/client";
import { ColorLegend } from "../components/ColorLegend";
import { DisqualificationIndicator } from "../components/DisqualificationIndicator";
import { GradeBadge } from "../components/GradeBadge";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { MemberProfileModal } from "../components/MemberProfileModal";
import { USMap } from "../components/USMap";
import type { DashboardStats, MapData, Member } from "../types";
import { STATE_NAMES } from "../utils/colorScale";

type Chamber = "house" | "senate" | "both";

export function MapView() {
  const [chamber, setChamber] = useState<Chamber>("both");
  const [mapData, setMapData] = useState<MapData | null>(null);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);

  const [selectedState, setSelectedState] = useState<string | null>(null);
  const [stateMembers, setStateMembers] = useState<Member[]>([]);
  const [stateLoading, setStateLoading] = useState(false);
  const [selectedMemberId, setSelectedMemberId] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      getMapData(chamber === "both" ? undefined : chamber),
      getStats(),
    ])
      .then(([map, s]) => {
        setMapData(map);
        setStats(s);
      })
      .finally(() => setLoading(false));
  }, [chamber]);

  function handleStateClick(stateCode: string) {
    setSelectedState(stateCode);
    setStateLoading(true);
    getMembers({ state: stateCode, chamber: chamber === "both" ? undefined : chamber, sort: "score", page_size: 100 })
      .then((res) => setStateMembers(res.members))
      .finally(() => setStateLoading(false));
  }

  function handleBack() {
    setSelectedState(null);
    setStateMembers([]);
  }

  return (
    <div>
      {/* Header row */}
      <div className="mb-4 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white">Congress Economist Alignment Map</h1>
          <p className="text-sm text-gray-400 mt-1">
            Scoring active Democratic members on economist-consensus policy alignment
          </p>
        </div>
        <div className="flex rounded-md overflow-hidden border border-gray-700">
          {(["both", "house", "senate"] as Chamber[]).map((c) => (
            <button
              key={c}
              onClick={() => setChamber(c)}
              className={`px-4 py-2 text-sm font-medium capitalize transition-colors ${
                chamber === c
                  ? "bg-blue-600 text-white"
                  : "bg-gray-800 text-gray-300 hover:bg-gray-700"
              }`}
            >
              {c}
            </button>
          ))}
        </div>
      </div>

      {/* Stats cards */}
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-4">
          <StatCard label="Members graded" value={stats.graded_count} />
          <StatCard
            label="Avg score"
            value={stats.avg_score !== null ? stats.avg_score.toFixed(1) : "—"}
          />
          <StatCard label="Disqualified" value={stats.disqualified_count} />
          <StatCard
            label="Top grade (A+)"
            value={stats.grade_distribution["A+"] ?? 0}
          />
        </div>
      )}

      {loading ? (
        <LoadingSpinner />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Map */}
          <div className="lg:col-span-2 bg-gray-800 rounded-xl border border-gray-700 p-4">
            <USMap
              stateScores={mapData?.states ?? []}
              selectedState={selectedState}
              onStateClick={handleStateClick}
            />
            <ColorLegend />
          </div>

          {/* Sidebar */}
          <div className={`bg-gray-800 rounded-xl border border-gray-700 overflow-hidden flex flex-col transition-all duration-200 ${selectedState ? "translate-x-0 opacity-100" : "translate-x-0 opacity-100"}`}>
            {selectedState ? (
              <>
                <div className="px-4 py-3 border-b border-gray-700 flex items-center gap-2">
                  <button
                    onClick={handleBack}
                    className="text-blue-400 hover:text-blue-300 text-sm"
                  >
                    ← Back
                  </button>
                  <h2 className="font-semibold text-white">
                    {STATE_NAMES[selectedState] ?? selectedState}
                  </h2>
                </div>
                <div className="overflow-y-auto flex-1">
                  {stateLoading ? (
                    <div className="p-4">
                      <LoadingSpinner />
                    </div>
                  ) : stateMembers.length === 0 ? (
                    <p className="text-gray-500 text-sm p-4">No data for this selection.</p>
                  ) : (
                    stateMembers.map((m) => (
                      <div
                        key={m.id}
                        className="flex items-center justify-between px-4 py-2.5 border-b border-gray-700/50 hover:bg-gray-700/40"
                      >
                        <div className="min-w-0">
                          <button
                            onClick={() => setSelectedMemberId(m.id)}
                            className="text-sm font-medium text-blue-400 hover:text-blue-300 truncate block text-left"
                          >
                            {m.first_name} {m.last_name}
                          </button>
                          <div className="text-xs text-gray-500 capitalize">
                            {m.chamber}
                            {m.district ? ` · Dist. ${m.district}` : ""}
                          </div>
                        </div>
                        <div className="flex items-center gap-2 ml-2 shrink-0">
                          {m.score ? (
                            <>
                              <span className="text-sm text-gray-300">{m.score.economic_score}</span>
                              <GradeBadge grade={m.score.grade} disqualified={m.score.disqualified} />
                              <DisqualificationIndicator score={m.score} compact />
                            </>
                          ) : (
                            <span className="text-xs text-gray-600">—</span>
                          )}
                        </div>
                      </div>
                    ))
                  )}
                </div>
              </>
            ) : (
              <>
                <div className="px-4 py-3 border-b border-gray-700">
                  <h2 className="font-semibold text-white">States</h2>
                  {stats && (
                    <p className="text-xs text-gray-400 mt-0.5">
                      {stats.total_members} members · {stats.graded_count} graded
                    </p>
                  )}
                </div>
                <div className="overflow-y-auto flex-1">
                  {mapData?.states.length === 0 ? (
                    <p className="text-gray-500 text-sm p-4">No data yet.</p>
                  ) : (
                    mapData?.states
                      .slice()
                      .sort((a, b) => a.state.localeCompare(b.state))
                      .map((s) => (
                        <button
                          key={s.state}
                          onClick={() => handleStateClick(s.state)}
                          className="w-full flex items-center justify-between px-4 py-2.5 border-b border-gray-700/50 hover:bg-gray-700/50 text-left"
                        >
                          <span className="font-medium text-sm text-white">
                            {STATE_NAMES[s.state] ?? s.state}
                          </span>
                          <div className="flex items-center gap-3 text-sm text-gray-400">
                            <span>{s.member_count}m</span>
                            {s.top_grade && (
                              <GradeBadge grade={s.top_grade} />
                            )}
                          </div>
                        </button>
                      ))
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      )}
      {selectedMemberId && (
        <MemberProfileModal
          memberId={selectedMemberId}
          onClose={() => setSelectedMemberId(null)}
        />
      )}
    </div>
  );
}

function StatCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="bg-gray-800 rounded-lg border border-gray-700 px-4 py-3">
      <div className="text-xs text-gray-400">{label}</div>
      <div className="text-xl font-bold text-white mt-0.5">{value}</div>
    </div>
  );
}
