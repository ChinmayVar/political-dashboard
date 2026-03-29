export interface Policy {
  id: number;
  name: string;
  description: string;
  what_counts: string;
  plus_score: number;
  minus_score: number;
  consensus_pct: string;
  consensus_source: string;
}

export interface PolicyScore {
  policy_id: number;
  policy_name: string;
  score: number;
  max_score: number;
  min_score: number;
  position: "supports" | "opposes" | "no_evidence";
  evidence: string | null;
  sources: string[];
  confidence: "high" | "medium" | "low";
  evidence_source: "bill_vote" | "cosponsorship" | "web_search" | "floor_statement" | "no_evidence";
  source_url: string | null;
  source_date: string | null;
}

export interface DisqualifierCheck {
  disqualifier_id: number;
  disqualifier_name: string;
  passed: boolean;
  evidence: string | null;
  sources: string[];
}

export interface MemberScore {
  economic_score: number;
  grade: string;
  disqualified: boolean;
  disqualifier_reasons: string[];
  overall_confidence: "high" | "medium" | "low";
  low_confidence_policies: unknown[];
  stated_voted_conflicts: unknown[];
  graded_at: string | null;
}

export interface Member {
  id: string;
  first_name: string;
  last_name: string;
  state: string;
  district: string | null;
  chamber: "house" | "senate";
  party: string;
  photo_url: string | null;
  in_office: boolean;
  score: MemberScore | null;
}

export interface MemberDetail extends Member {
  website: string | null;
  congress_start_year: number | null;
  policy_scores: PolicyScore[];
  disqualifier_checks: DisqualifierCheck[];
}

export interface RankingsResponse {
  total: number;
  page: number;
  page_size: number;
  members: Member[];
}

export interface StateScore {
  state: string;
  avg_score: number | null;
  member_count: number;
  top_grade: string | null;
}

export interface MapData {
  states: StateScore[];
}

export interface DashboardStats {
  total_members: number;
  graded_count: number;
  disqualified_count: number;
  grade_distribution: Record<string, number>;
  avg_score: number | null;
}
