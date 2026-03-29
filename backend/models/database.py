from datetime import datetime
from typing import Optional
from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Integer, String, Text,
    create_engine, func, inspect, text
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

DATABASE_URL = "sqlite:///./data/political_dashboard.db"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


class Base(DeclarativeBase):
    pass


class Member(Base):
    __tablename__ = "members"

    id: Mapped[str] = mapped_column(String, primary_key=True)
    first_name: Mapped[str] = mapped_column(String, nullable=False)
    last_name: Mapped[str] = mapped_column(String, nullable=False)
    state: Mapped[str] = mapped_column(String(2), nullable=False)
    district: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    chamber: Mapped[str] = mapped_column(String, nullable=False)  # "house" | "senate"
    party: Mapped[str] = mapped_column(String, nullable=False)
    photo_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    in_office: Mapped[bool] = mapped_column(Boolean, default=True)
    congress_start_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    score: Mapped[Optional["MemberScore"]] = relationship("MemberScore", back_populates="member", uselist=False)
    policy_scores: Mapped[list["PolicyScore"]] = relationship("PolicyScore", back_populates="member")
    disqualifier_checks: Mapped[list["DisqualifierCheck"]] = relationship("DisqualifierCheck", back_populates="member")
    voting_records: Mapped[list["VotingRecord"]] = relationship("VotingRecord", back_populates="member")


class Policy(Base):
    __tablename__ = "policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    what_counts: Mapped[str] = mapped_column(Text, nullable=False)
    plus_score: Mapped[int] = mapped_column(Integer, nullable=False)
    minus_score: Mapped[int] = mapped_column(Integer, nullable=False)  # stored as negative
    consensus_pct: Mapped[str] = mapped_column(String, nullable=False)
    consensus_source: Mapped[str] = mapped_column(String, nullable=False)

    policy_scores: Mapped[list["PolicyScore"]] = relationship("PolicyScore", back_populates="policy")


class Disqualifier(Base):
    __tablename__ = "disqualifiers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    failure_trigger: Mapped[str] = mapped_column(Text, nullable=False)

    checks: Mapped[list["DisqualifierCheck"]] = relationship("DisqualifierCheck", back_populates="disqualifier")


class MemberScore(Base):
    __tablename__ = "member_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[str] = mapped_column(String, ForeignKey("members.id"), unique=True)
    economic_score: Mapped[int] = mapped_column(Integer, default=0)
    grade: Mapped[str] = mapped_column(String, default="F")
    disqualified: Mapped[bool] = mapped_column(Boolean, default=False)
    disqualifier_reasons: Mapped[list] = mapped_column(JSON, default=list)
    overall_confidence: Mapped[str] = mapped_column(String, default="low")
    low_confidence_policies: Mapped[list] = mapped_column(JSON, default=list)
    stated_voted_conflicts: Mapped[list] = mapped_column(JSON, default=list)
    graded_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    member: Mapped["Member"] = relationship("Member", back_populates="score")


class PolicyScore(Base):
    __tablename__ = "policy_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[str] = mapped_column(String, ForeignKey("members.id"))
    policy_id: Mapped[int] = mapped_column(Integer, ForeignKey("policies.id"))
    score: Mapped[int] = mapped_column(Integer, default=0)
    position: Mapped[str] = mapped_column(String, default="no_evidence")  # supports|opposes|mixed|proposal_specific|insufficient_evidence|no_evidence
    issue_stance: Mapped[str] = mapped_column(String, default="insufficient_evidence")
    proposal_stance: Mapped[str] = mapped_column(String, default="insufficient_evidence")
    evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    confidence: Mapped[str] = mapped_column(String, default="low")
    evidence_source: Mapped[str] = mapped_column(String, default="no_evidence")  # bill_vote|cosponsorship|floor_statement|web_search|no_evidence
    source_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    source_date: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    stance_label: Mapped[str] = mapped_column(String, default="insufficient evidence")
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0)
    rationale: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evidence_items: Mapped[list] = mapped_column(JSON, default=list)
    stance_details: Mapped[dict] = mapped_column(JSON, default=dict)
    contradiction_notes: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=func.now(), onupdate=func.now())

    member: Mapped["Member"] = relationship("Member", back_populates="policy_scores")
    policy: Mapped["Policy"] = relationship("Policy", back_populates="policy_scores")


class DisqualifierCheck(Base):
    __tablename__ = "disqualifier_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[str] = mapped_column(String, ForeignKey("members.id"))
    disqualifier_id: Mapped[int] = mapped_column(Integer, ForeignKey("disqualifiers.id"))
    passed: Mapped[bool] = mapped_column(Boolean, default=True)  # True = NOT disqualified
    evidence: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sources: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    member: Mapped["Member"] = relationship("Member", back_populates="disqualifier_checks")
    disqualifier: Mapped["Disqualifier"] = relationship("Disqualifier", back_populates="checks")


class VotingRecord(Base):
    __tablename__ = "voting_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    member_id: Mapped[str] = mapped_column(String, ForeignKey("members.id"))
    bill_id: Mapped[str] = mapped_column(String, nullable=False)
    bill_title: Mapped[str] = mapped_column(String, nullable=False)
    vote_position: Mapped[str] = mapped_column(String, nullable=False)  # Yes/No/Not Voting
    vote_date: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    congress: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    session: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    source: Mapped[str] = mapped_column(String, default="propublica")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=func.now())

    member: Mapped["Member"] = relationship("Member", back_populates="voting_records")


def init_db():
    Base.metadata.create_all(bind=engine)
    _ensure_runtime_columns()


def _ensure_runtime_columns() -> None:
    inspector = inspect(engine)
    if "policy_scores" not in inspector.get_table_names():
        return

    existing_columns = {column["name"] for column in inspector.get_columns("policy_scores")}
    additions = {
        "issue_stance": "ALTER TABLE policy_scores ADD COLUMN issue_stance TEXT DEFAULT 'insufficient_evidence'",
        "proposal_stance": "ALTER TABLE policy_scores ADD COLUMN proposal_stance TEXT DEFAULT 'insufficient_evidence'",
        "evidence_items": "ALTER TABLE policy_scores ADD COLUMN evidence_items JSON DEFAULT '[]'",
        "stance_details": "ALTER TABLE policy_scores ADD COLUMN stance_details JSON DEFAULT '{}'",
        "stance_label": "ALTER TABLE policy_scores ADD COLUMN stance_label TEXT DEFAULT 'insufficient evidence'",
        "confidence_score": "ALTER TABLE policy_scores ADD COLUMN confidence_score FLOAT DEFAULT 0",
        "rationale": "ALTER TABLE policy_scores ADD COLUMN rationale TEXT",
        "contradiction_notes": "ALTER TABLE policy_scores ADD COLUMN contradiction_notes JSON DEFAULT '[]'",
    }

    with engine.begin() as conn:
        for column_name, ddl in additions.items():
            if column_name not in existing_columns:
                conn.execute(text(ddl))
