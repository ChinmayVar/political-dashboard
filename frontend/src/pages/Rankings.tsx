import { useEffect, useState } from "react";
import { getMembers } from "../api/client";
import type { MembersParams } from "../api/client";
import { DisqualificationIndicator } from "../components/DisqualificationIndicator";
import { GradeBadge } from "../components/GradeBadge";
import { LoadingSpinner } from "../components/LoadingSpinner";
import { MemberProfileModal } from "../components/MemberProfileModal";
import type { Member, RankingsResponse } from "../types";

const US_STATES = [
  "AL","AK","AZ","AR","CA","CO","CT","DE","FL","GA","HI","ID","IL","IN","IA",
  "KS","KY","LA","ME","MD","MA","MI","MN","MS","MO","MT","NE","NV","NH","NJ",
  "NM","NY","NC","ND","OH","OK","OR","PA","RI","SC","SD","TN","TX","UT","VT",
  "VA","WA","WV","WI","WY",
];

const GRADES = ["A+", "A", "B", "C", "D", "F"];
const GRADE_RANK: Record<string, number> = {
  "A+": 0,
  A: 1,
  B: 2,
  C: 3,
  D: 4,
  F: 5,
};
type SortKey = "name" | "state" | "chamber" | "score" | "grade" | "disqualified";
type SortDirection = "asc" | "desc";

export function Rankings() {
  const [data, setData] = useState<RankingsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [params, setParams] = useState<MembersParams>({ sort: "score", page: 1, page_size: 1000 });
  const [disqualifiedFilter, setDisqualifiedFilter] = useState<"all" | "yes" | "no">("all");
  const [selectedMemberId, setSelectedMemberId] = useState<string | null>(null);
  const [sortKey, setSortKey] = useState<SortKey>("score");
  const [sortDirection, setSortDirection] = useState<SortDirection>("desc");

  function setParam<K extends keyof MembersParams>(key: K, value: MembersParams[K]) {
    setParams((p) => ({ ...p, [key]: value, page: 1 }));
  }

  useEffect(() => {
    setLoading(true);
    getMembers(params)
      .then(setData)
      .finally(() => setLoading(false));
  }, [params]);

  const members = (data?.members ?? [])
    .filter((member) => {
      if (disqualifiedFilter === "yes") return member.score?.disqualified === true;
      if (disqualifiedFilter === "no") return member.score?.disqualified !== true;
      return true;
    })
    .sort((left, right) => compareMembers(left, right, sortKey, sortDirection));

  function handleSort(nextKey: SortKey) {
    if (sortKey === nextKey) {
      setSortDirection((current) => (current === "asc" ? "desc" : "asc"));
      return;
    }
    setSortKey(nextKey);
    setSortDirection(nextKey === "score" ? "desc" : "asc");
  }

  return (
    <div>
      <h1 className="text-2xl font-bold text-white mb-5">Rankings</h1>

      {/* Filter bar */}
      <div className="bg-gray-800 rounded-xl border border-gray-700 p-4 mb-5 flex flex-wrap gap-3 items-end">
        <div className="flex flex-col gap-1">
          <label className="text-xs text-gray-400 font-medium">Search</label>
          <input
            type="text"
            placeholder="Name..."
            className="bg-gray-700 border border-gray-600 rounded px-3 py-1.5 text-sm text-white placeholder-gray-500 focus:outline-none focus:ring-1 focus:ring-blue-500 w-44"
            onChange={(e) => setParam("search", e.target.value || undefined)}
          />
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-xs text-gray-400 font-medium">Chamber</label>
          <select
            className="bg-gray-700 border border-gray-600 rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:ring-1 focus:ring-blue-500"
            onChange={(e) => setParam("chamber", (e.target.value as "house" | "senate") || undefined)}
          >
            <option value="">Both</option>
            <option value="house">House</option>
            <option value="senate">Senate</option>
          </select>
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-xs text-gray-400 font-medium">State</label>
          <select
            className="bg-gray-700 border border-gray-600 rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:ring-1 focus:ring-blue-500"
            onChange={(e) => setParam("state", e.target.value || undefined)}
          >
            <option value="">All</option>
            {US_STATES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-xs text-gray-400 font-medium">Grade</label>
          <select
            className="bg-gray-700 border border-gray-600 rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:ring-1 focus:ring-blue-500"
            onChange={(e) => setParam("grade", e.target.value || undefined)}
          >
            <option value="">All</option>
            {GRADES.map((g) => <option key={g} value={g}>{g}</option>)}
          </select>
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-xs text-gray-400 font-medium">Disqualified</label>
          <select
            className="bg-gray-700 border border-gray-600 rounded px-2 py-1.5 text-sm text-white focus:outline-none focus:ring-1 focus:ring-blue-500"
            value={disqualifiedFilter}
            onChange={(e) => setDisqualifiedFilter(e.target.value as "all" | "yes" | "no")}
          >
            <option value="all">All</option>
            <option value="yes">Yes</option>
            <option value="no">No</option>
          </select>
        </div>
      </div>

      {/* Table */}
      {loading ? (
        <LoadingSpinner />
      ) : (
        <>
          <div className="text-sm text-gray-400 mb-3">{members.length} members</div>
          <div className="overflow-x-auto rounded-xl border border-gray-700">
            <table className="w-full text-sm">
              <thead className="bg-gray-800 text-gray-400 text-xs uppercase tracking-wide">
                <tr>
                  <HeaderCell label="Name" sortKey="name" activeKey={sortKey} direction={sortDirection} onClick={handleSort} align="left" />
                  <HeaderCell label="State" sortKey="state" activeKey={sortKey} direction={sortDirection} onClick={handleSort} align="left" />
                  <HeaderCell label="Chamber" sortKey="chamber" activeKey={sortKey} direction={sortDirection} onClick={handleSort} align="left" />
                  <HeaderCell label="Economic Score" sortKey="score" activeKey={sortKey} direction={sortDirection} onClick={handleSort} align="right" />
                  <HeaderCell label="Grade" sortKey="grade" activeKey={sortKey} direction={sortDirection} onClick={handleSort} align="center" />
                  <HeaderCell label="Disqualification" sortKey="disqualified" activeKey={sortKey} direction={sortDirection} onClick={handleSort} align="center" />
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-700/50">
                {members.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="text-center py-12 text-gray-500">
                      No members found for the current filters.
                    </td>
                  </tr>
                ) : (
                  members.map((m: Member) => (
                    <tr
                      key={m.id}
                      className={`bg-gray-900 transition-colors cursor-pointer hover:bg-gray-800/50 ${m.score?.disqualified ? "bg-amber-500/[0.03]" : ""}`}
                      onClick={() => setSelectedMemberId(m.id)}
                    >
                      <td className="px-4 py-3">
                        <button className="font-medium text-blue-400 hover:text-blue-300 text-left">
                          {m.first_name} {m.last_name}
                        </button>
                      </td>
                      <td className="px-4 py-3 text-gray-300">{m.state}</td>
                      <td className="px-4 py-3 text-gray-300 capitalize">{m.chamber}</td>
                      <td className="px-4 py-3 text-right text-gray-200">
                        {m.score?.economic_score ?? "—"}
                      </td>
                      <td className="px-4 py-3 text-center">
                        {m.score ? (
                          <GradeBadge
                            grade={m.score.grade}
                            disqualified={m.score.disqualified}
                            size="sm"
                          />
                        ) : (
                          <span className="text-gray-600">—</span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-center">
                        <DisqualificationIndicator
                          score={m.score}
                          compact
                        />
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </>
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

function HeaderCell({
  label,
  sortKey,
  activeKey,
  direction,
  onClick,
  align,
}: {
  label: string;
  sortKey: SortKey;
  activeKey: SortKey;
  direction: SortDirection;
  onClick: (key: SortKey) => void;
  align: "left" | "right" | "center";
}) {
  const alignment = align === "right" ? "text-right" : align === "center" ? "text-center" : "text-left";
  const active = activeKey === sortKey;
  return (
    <th className={`px-4 py-3 ${alignment}`}>
      <button className="inline-flex items-center gap-1 hover:text-gray-200" onClick={() => onClick(sortKey)}>
        {label}
        <span className={active ? "text-gray-200" : "text-gray-600"}>{active ? (direction === "asc" ? "↑" : "↓") : "↕"}</span>
      </button>
    </th>
  );
}

function compareMembers(left: Member, right: Member, key: SortKey, direction: SortDirection): number {
  const dir = direction === "asc" ? 1 : -1;
  const leftName = `${left.last_name} ${left.first_name}`;
  const rightName = `${right.last_name} ${right.first_name}`;
  const leftScore = left.score?.economic_score ?? Number.NEGATIVE_INFINITY;
  const rightScore = right.score?.economic_score ?? Number.NEGATIVE_INFINITY;
  const leftGrade = left.score?.grade ?? "";
  const rightGrade = right.score?.grade ?? "";
  const leftDisq = left.score?.disqualified ? 1 : 0;
  const rightDisq = right.score?.disqualified ? 1 : 0;

  let result = 0;
  switch (key) {
    case "name":
      result = leftName.localeCompare(rightName);
      break;
    case "state":
      result = left.state.localeCompare(right.state);
      break;
    case "chamber":
      result = left.chamber.localeCompare(right.chamber);
      break;
    case "score":
      result = leftScore - rightScore;
      break;
    case "grade":
      result = (GRADE_RANK[leftGrade] ?? Number.MAX_SAFE_INTEGER) - (GRADE_RANK[rightGrade] ?? Number.MAX_SAFE_INTEGER);
      break;
    case "disqualified":
      result = leftDisq - rightDisq;
      break;
  }

  if (result === 0) {
    result = leftName.localeCompare(rightName);
  }
  return result * dir;
}
