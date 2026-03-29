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
  evidence_items: EvidenceItem[];
  stance_details: StanceDetails;
  policy_id: number;
  policy_name: string;
  score: number;
  max_score: number;
  min_score: number;
  position: "supports" | "opposes" | "mixed" | "proposal_specific" | "insufficient_evidence" | "no_evidence";
  issue_stance: "supports" | "opposes" | "mixed" | "proposal_specific" | "insufficient_evidence";
  proposal_stance: "supports" | "opposes" | "mixed" | "proposal_specific" | "insufficient_evidence";
  evidence: string | null;
  sources: string[];
  confidence: "high" | "medium" | "low";
  stance_label: string;
  confidence_score: number;
  rationale: string | null;
  contradiction_notes: string[];
  evidence_source: "bill_vote" | "sponsorship" | "cosponsorship" | "web_search" | "floor_statement" | "official_statement" | "issue_organization" | "news_report" | "no_evidence";
  source_url: string | null;
  source_date: string | null;
}

export interface EvidenceItem {
  direction: "support" | "oppose";
  summary: string;
  evidence_type: string;
  evidence_source: string;
  source_quality: "official_record" | "direct_statement" | "issue_specific_source" | "high_quality_reporting" | "tertiary" | "none";
  source_url: string | null;
  source_date: string | null;
  sources: string[];
  scope: "issue" | "proposal";
  weight: number;
  confidence: "high" | "medium" | "low";
}

export interface StanceDetails {
  issue_stance: PolicyScore["issue_stance"];
  proposal_stance: PolicyScore["proposal_stance"];
  confidence: PolicyScore["confidence"];
  support_weight: number;
  oppose_weight: number;
  has_contradiction: boolean;
  summary: string[];
  dominant_evidence_summary: string | null;
  reason?: string;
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
  photo_url_candidates: string[];
  in_office: boolean;
  score: MemberScore | null;
  disqualifier_checks?: DisqualifierCheck[];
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
