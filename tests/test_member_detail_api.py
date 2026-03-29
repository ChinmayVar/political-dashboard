from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from backend.api.deps import get_db
from backend.api.routes import router
from backend.models.database import Base, Disqualifier, DisqualifierCheck, Member, MemberScore, Policy, PolicyScore


def test_member_detail_exposes_stance_metadata():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        session.add(Member(
            id="W000001",
            first_name="Test",
            last_name="Member",
            state="RI",
            district=None,
            chamber="senate",
            party="D",
            photo_url="https://www.congress.gov/img/member/W000001_200.jpg",
            in_office=True,
        ))
        session.add(Disqualifier(
            id=1,
            name="Party affiliation",
            description="desc",
            failure_trigger="trigger",
        ))
        session.add(Policy(
            id=1,
            name="Carbon tax / carbon pricing",
            description="desc",
            what_counts="counts",
            plus_score=8,
            minus_score=-4,
            consensus_pct="80%",
            consensus_source="source",
        ))
        session.add(MemberScore(
            member_id="W000001",
            economic_score=8,
            grade="D",
            disqualified=False,
            overall_confidence="high",
        ))
        session.add(PolicyScore(
            member_id="W000001",
            policy_id=1,
            score=8,
            position="supports",
            issue_stance="supports",
            proposal_stance="proposal_specific",
            evidence="Sponsored a carbon fee bill.",
            sources=["https://www.whitehouse.senate.gov/news/release"],
            confidence="high",
            evidence_source="cosponsorship",
            source_url="https://www.whitehouse.senate.gov/news/release",
            source_date="2025-01-01",
            evidence_items=[{
                "direction": "support",
                "summary": "Sponsored a carbon fee bill.",
                "evidence_type": "sponsorship",
                "evidence_source": "sponsorship",
                "source_quality": "official_record",
                "source_url": "https://www.whitehouse.senate.gov/news/release",
                "source_date": "2025-01-01",
                "sources": ["https://www.whitehouse.senate.gov/news/release"],
                "scope": "issue",
                "weight": 11.5,
                "confidence": "high",
            }],
            stance_details={
                "issue_stance": "supports",
                "proposal_stance": "proposal_specific",
                "confidence": "high",
                "support_weight": 11.5,
                "oppose_weight": 0.0,
                "has_contradiction": False,
                "summary": [],
                "dominant_evidence_summary": "Sponsored a carbon fee bill.",
            },
        ))
        session.add(DisqualifierCheck(
            member_id="W000001",
            disqualifier_id=1,
            passed=False,
            evidence="Independent caucus mismatch",
            sources=["https://example.com/party"],
        ))
        session.commit()

    app = FastAPI()
    app.include_router(router)

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    client = TestClient(app)
    response = client.get("/members/W000001")
    assert response.status_code == 200

    body = response.json()
    policy = body["policy_scores"][0]

    assert body["photo_url"] == "https://unitedstates.github.io/images/congress/225x275/W000001.jpg"
    assert body["photo_url_candidates"][0] == "https://unitedstates.github.io/images/congress/225x275/W000001.jpg"
    assert "https://bioguide.congress.gov/bioguide/photo/W/W000001.jpg" in body["photo_url_candidates"]
    assert policy["issue_stance"] == "supports"
    assert policy["proposal_stance"] == "proposal_specific"
    assert policy["evidence_items"][0]["source_quality"] == "official_record"
    assert policy["stance_details"]["support_weight"] == 11.5
    assert body["disqualifier_checks"][0]["disqualifier_name"] == "Party affiliation"


def test_members_list_exposes_normalized_photo_candidates():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        session.add(Member(
            id="A000001",
            first_name="Alex",
            last_name="Example",
            state="CA",
            district="12",
            chamber="house",
            party="D",
            photo_url="https://www.congress.gov/img/member/A000001_200.jpg",
            in_office=True,
        ))
        session.add(Disqualifier(
            id=2,
            name="Voting rights",
            description="desc",
            failure_trigger="trigger",
        ))
        session.add(MemberScore(
            member_id="A000001",
            economic_score=10,
            grade="C",
            disqualified=True,
            disqualifier_reasons=["Voting rights — voted the wrong way"],
            overall_confidence="medium",
        ))
        session.add(DisqualifierCheck(
            member_id="A000001",
            disqualifier_id=2,
            passed=False,
            evidence="Voted the wrong way",
            sources=[],
        ))
        session.commit()

    app = FastAPI()
    app.include_router(router)

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db

    client = TestClient(app)
    response = client.get("/members")
    assert response.status_code == 200

    member = response.json()["members"][0]
    assert member["photo_url"] == "https://unitedstates.github.io/images/congress/225x275/A000001.jpg"
    assert member["photo_url_candidates"][0] == "https://unitedstates.github.io/images/congress/225x275/A000001.jpg"
    assert "https://clerk.house.gov/images/members/A000001.jpg" in member["photo_url_candidates"]
    assert member["score"]["disqualified"] is True
