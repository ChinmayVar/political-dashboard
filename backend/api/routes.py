from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from backend.api.deps import get_db
from backend.api.schemas import (
    DashboardStats,
    DisqualifierCheckOut,
    HealthResponse,
    MapData,
    MemberBrief,
    MemberDetail,
    MemberScoreOut,
    PolicyOut,
    PolicyScoreOut,
    RankingsResponse,
    StateScore,
)
from backend.grader.utils import best_grade, GRADE_ORDER
from backend.models.database import Disqualifier, Member, MemberScore, Policy, PolicyScore, DisqualifierCheck

router = APIRouter()


def _resolved_evidence_source(policy_score: PolicyScore) -> str:
    if policy_score.evidence_source and policy_score.evidence_source != "no_evidence":
        return policy_score.evidence_source

    evidence = (policy_score.evidence or "").lower()
    if evidence.startswith("voted"):
        return "bill_vote"
    if evidence.startswith("cosponsored") or evidence.startswith("sponsored"):
        return "cosponsorship"
    if evidence:
        return "floor_statement"
    return "no_evidence"


@router.get("/health", response_model=HealthResponse)
def health():
    return HealthResponse(status="ok")


@router.get("/policies", response_model=list[PolicyOut])
def list_policies(db: Session = Depends(get_db)):
    policies = db.execute(select(Policy).order_by(Policy.id)).scalars().all()
    return policies


@router.get("/policies/{policy_id}", response_model=PolicyOut)
def get_policy(policy_id: int, db: Session = Depends(get_db)):
    policy = db.get(Policy, policy_id)
    if not policy:
        raise HTTPException(status_code=404, detail="Policy not found")
    return policy


@router.get("/members", response_model=RankingsResponse)
def list_members(
    chamber: Optional[str] = Query(None, description="house or senate"),
    state: Optional[str] = Query(None, description="2-char state code"),
    grade: Optional[str] = Query(None, description="A+, A, B, C, D, or F"),
    disqualified: Optional[bool] = Query(None),
    search: Optional[str] = Query(None, description="Search by name"),
    sort: str = Query("score", description="score, name, or state"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Member)
        .outerjoin(MemberScore, Member.id == MemberScore.member_id)
        .options(selectinload(Member.score))
    )

    if chamber:
        stmt = stmt.where(Member.chamber == chamber)
    if state:
        stmt = stmt.where(Member.state == state.upper())
    if grade:
        stmt = stmt.where(MemberScore.grade == grade)
    if disqualified is not None:
        stmt = stmt.where(MemberScore.disqualified == disqualified)
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(
            (Member.first_name.ilike(pattern)) | (Member.last_name.ilike(pattern))
        )

    if sort == "score":
        stmt = stmt.order_by(MemberScore.economic_score.desc().nullslast())
    elif sort == "name":
        stmt = stmt.order_by(Member.last_name, Member.first_name)
    elif sort == "state":
        stmt = stmt.order_by(Member.state, Member.last_name)

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    members = db.execute(stmt.offset((page - 1) * page_size).limit(page_size)).scalars().all()

    return RankingsResponse(
        total=total,
        page=page,
        page_size=page_size,
        members=members,
    )


@router.get("/members/{member_id}", response_model=MemberDetail)
def get_member(member_id: str, db: Session = Depends(get_db)):
    member = db.execute(
        select(Member)
        .where(Member.id == member_id)
        .options(
            selectinload(Member.score),
            selectinload(Member.policy_scores).selectinload(PolicyScore.policy),
            selectinload(Member.disqualifier_checks).selectinload(DisqualifierCheck.disqualifier),
        )
    ).scalar_one_or_none()

    if not member:
        raise HTTPException(status_code=404, detail="Member not found")

    policy_scores_out = [
        PolicyScoreOut(
            policy_id=ps.policy_id,
            policy_name=ps.policy.name,
            score=ps.score,
            max_score=ps.policy.plus_score,
            min_score=ps.policy.minus_score,
            position=ps.position,
            evidence=ps.evidence,
            sources=ps.sources or [],
            confidence=ps.confidence,
            evidence_source=_resolved_evidence_source(ps),
            source_url=ps.source_url or (ps.sources[0] if ps.sources else None),
            source_date=ps.source_date,
        )
        for ps in member.policy_scores
    ]

    disq_checks_out = [
        DisqualifierCheckOut(
            disqualifier_id=dc.disqualifier_id,
            disqualifier_name=dc.disqualifier.name,
            passed=dc.passed,
            evidence=dc.evidence,
            sources=dc.sources or [],
        )
        for dc in member.disqualifier_checks
    ]

    return MemberDetail(
        id=member.id,
        first_name=member.first_name,
        last_name=member.last_name,
        state=member.state,
        district=member.district,
        chamber=member.chamber,
        party=member.party,
        photo_url=member.photo_url,
        website=member.website,
        in_office=member.in_office,
        congress_start_year=member.congress_start_year,
        score=member.score,
        policy_scores=policy_scores_out,
        disqualifier_checks=disq_checks_out,
    )


@router.get("/map", response_model=MapData)
def get_map_data(
    chamber: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    stmt = (
        select(
            Member.state,
            func.count(Member.id).label("member_count"),
            func.avg(MemberScore.economic_score).label("avg_score"),
        )
        .outerjoin(MemberScore, Member.id == MemberScore.member_id)
        .group_by(Member.state)
    )
    if chamber:
        stmt = stmt.where(Member.chamber == chamber)

    rows = db.execute(stmt).all()

    states = []
    for row in rows:
        # Get top grade for state
        grade_stmt = (
            select(MemberScore.grade)
            .join(Member, Member.id == MemberScore.member_id)
            .where(Member.state == row.state)
            .where(MemberScore.grade.isnot(None))
        )
        if chamber:
            grade_stmt = grade_stmt.where(Member.chamber == chamber)
        grades = db.execute(grade_stmt).scalars().all()
        top_grade = best_grade(grades) if grades else None

        states.append(
            StateScore(
                state=row.state,
                avg_score=round(row.avg_score, 1) if row.avg_score is not None else None,
                member_count=row.member_count,
                top_grade=top_grade,
            )
        )

    return MapData(states=states)


@router.get("/stats", response_model=DashboardStats)
def get_stats(db: Session = Depends(get_db)):
    total_members = db.execute(select(func.count(Member.id))).scalar_one()
    graded_count = db.execute(
        select(func.count(MemberScore.id)).where(MemberScore.graded_at.isnot(None))
    ).scalar_one()
    disqualified_count = db.execute(
        select(func.count(MemberScore.id)).where(MemberScore.disqualified == True)
    ).scalar_one()

    grade_rows = db.execute(
        select(MemberScore.grade, func.count(MemberScore.id))
        .group_by(MemberScore.grade)
    ).all()
    grade_distribution = {row[0]: row[1] for row in grade_rows if row[0]}

    avg_score_row = db.execute(
        select(func.avg(MemberScore.economic_score)).where(MemberScore.graded_at.isnot(None))
    ).scalar_one()

    return DashboardStats(
        total_members=total_members,
        graded_count=graded_count,
        disqualified_count=disqualified_count,
        grade_distribution=grade_distribution,
        avg_score=round(avg_score_row, 1) if avg_score_row is not None else None,
    )
