from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class PolicyOut(BaseModel):
    id: int
    name: str
    description: str
    what_counts: str
    plus_score: int
    minus_score: int
    consensus_pct: str
    consensus_source: str

    model_config = {"from_attributes": True}


class PolicyScoreOut(BaseModel):
    class EvidenceItemOut(BaseModel):
        direction: str
        summary: str
        evidence_type: str
        evidence_source: str
        source_quality: str
        source_url: Optional[str] = None
        source_date: Optional[str] = None
        sources: list[str] = Field(default_factory=list)
        scope: str
        weight: float
        confidence: str

    class StanceDetailsOut(BaseModel):
        issue_stance: str
        proposal_stance: str
        confidence: str
        support_weight: float
        oppose_weight: float
        has_contradiction: bool
        summary: list[str] = Field(default_factory=list)
        dominant_evidence_summary: Optional[str] = None

    policy_id: int
    policy_name: str
    score: int
    max_score: int
    min_score: int
    position: str
    issue_stance: str = "insufficient_evidence"
    proposal_stance: str = "insufficient_evidence"
    evidence: Optional[str] = None
    sources: list[str] = Field(default_factory=list)
    confidence: str
    stance_label: str = "insufficient evidence"
    confidence_score: float = 0.0
    rationale: Optional[str] = None
    contradiction_notes: list[str] = Field(default_factory=list)
    evidence_source: str = "no_evidence"
    source_url: Optional[str] = None
    source_date: Optional[str] = None
    evidence_items: list[EvidenceItemOut] = Field(default_factory=list)
    stance_details: StanceDetailsOut

    model_config = {"from_attributes": True}


class DisqualifierOut(BaseModel):
    id: int
    name: str
    description: str
    failure_trigger: str

    model_config = {"from_attributes": True}


class DisqualifierCheckOut(BaseModel):
    disqualifier_id: int
    disqualifier_name: str
    passed: bool
    evidence: Optional[str] = None
    sources: list[str] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class MemberScoreOut(BaseModel):
    economic_score: int
    grade: str
    disqualified: bool
    disqualifier_reasons: list[str] = Field(default_factory=list)
    overall_confidence: str
    low_confidence_policies: list = Field(default_factory=list)
    stated_voted_conflicts: list = Field(default_factory=list)
    graded_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class MemberBrief(BaseModel):
    id: str
    first_name: str
    last_name: str
    state: str
    district: Optional[str] = None
    chamber: str
    party: str
    photo_url: Optional[str] = None
    photo_url_candidates: list[str] = Field(default_factory=list)
    in_office: bool
    score: Optional[MemberScoreOut] = None
    disqualifier_checks: list[DisqualifierCheckOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class MemberDetail(BaseModel):
    id: str
    first_name: str
    last_name: str
    state: str
    district: Optional[str] = None
    chamber: str
    party: str
    photo_url: Optional[str] = None
    photo_url_candidates: list[str] = Field(default_factory=list)
    website: Optional[str] = None
    in_office: bool
    congress_start_year: Optional[int] = None
    score: Optional[MemberScoreOut] = None
    policy_scores: list[PolicyScoreOut] = Field(default_factory=list)
    disqualifier_checks: list[DisqualifierCheckOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class RankingsResponse(BaseModel):
    total: int
    page: int
    page_size: int
    members: list[MemberBrief]


class StateScore(BaseModel):
    state: str
    avg_score: Optional[float] = None
    member_count: int
    top_grade: Optional[str] = None


class MapData(BaseModel):
    states: list[StateScore]


class DashboardStats(BaseModel):
    total_members: int
    graded_count: int
    disqualified_count: int
    grade_distribution: dict[str, int]
    avg_score: Optional[float] = None


class HealthResponse(BaseModel):
    status: str
