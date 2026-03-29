from sqlalchemy.orm import Session
from backend.models.database import Policy, Disqualifier, engine, Base

POLICIES = [
    {
        "id": 1,
        "name": "Carbon tax / carbon pricing",
        "description": "Support for a price on carbon emissions to internalize climate externalities.",
        "what_counts": "Explicit support for a price on carbon — not vague 'climate action' or cap-and-trade only.",
        "plus_score": 8,
        "minus_score": -4,
        "consensus_pct": "~97%",
        "consensus_source": "IGM",
    },
    {
        "id": 2,
        "name": "Oppose rent control",
        "description": "Opposition to rent ceilings which reduce housing supply and quality.",
        "what_counts": "Explicit opposition to rent ceilings — not just silence on the issue.",
        "plus_score": 8,
        "minus_score": -6,
        "consensus_pct": "~95%",
        "consensus_source": "IGM",
    },
    {
        "id": 3,
        "name": "Free trade / oppose protectionism",
        "description": "Opposition to broad tariffs and protectionist trade policy.",
        "what_counts": "Opposes broad tariffs; does not use 'jobs' as blanket excuse for protectionism. Jones Act reform counts as bonus evidence.",
        "plus_score": 8,
        "minus_score": -6,
        "consensus_pct": "~96%",
        "consensus_source": "IGM",
    },
    {
        "id": 4,
        "name": "YIMBY / zoning reform",
        "description": "Support for upzoning and reducing exclusionary zoning barriers.",
        "what_counts": "Supports upzoning, by-right permitting, reducing parking minimums, opposing exclusionary zoning. Mixed-use support captured here.",
        "plus_score": 7,
        "minus_score": -4,
        "consensus_pct": "~92%",
        "consensus_source": "housing econ",
    },
    {
        "id": 5,
        "name": "Congestion pricing",
        "description": "Support for road pricing to reduce traffic congestion and fund transit.",
        "what_counts": "Supports road pricing, tolling, urban access charges, or VMT-based taxation.",
        "plus_score": 6,
        "minus_score": -3,
        "consensus_pct": "~85%",
        "consensus_source": "IGM",
    },
    {
        "id": 6,
        "name": "Oppose mortgage interest deduction",
        "description": "Support for reforming or eliminating the mortgage interest deduction.",
        "what_counts": "Willing to reform or eliminate the MID.",
        "plus_score": 6,
        "minus_score": -2,
        "consensus_pct": "~90%",
        "consensus_source": "IGM",
    },
    {
        "id": 7,
        "name": "Permitting reform (NEPA/energy/infrastructure)",
        "description": "Support for streamlining environmental review and permitting for clean energy.",
        "what_counts": "Supports streamlining environmental review, reducing permitting timelines for clean energy/infrastructure. Distinct from YIMBY (housing) and deregulation (broad).",
        "plus_score": 5,
        "minus_score": -3,
        "consensus_pct": "~80-85%",
        "consensus_source": "expert",
    },
    {
        "id": 8,
        "name": "Immigration expansion (economic pathways)",
        "description": "Support for expanding legal immigration through skilled visa and labor market pathways.",
        "what_counts": "H-1B expansion, skilled visa reform, increasing legal labor market pathways — not just DACA/humanitarian.",
        "plus_score": 5,
        "minus_score": -4,
        "consensus_pct": "~96%",
        "consensus_source": "IGM + AEA",
    },
    {
        "id": 9,
        "name": "Oppose occupational licensing overreach",
        "description": "Support for reducing unnecessary licensing barriers to employment.",
        "what_counts": "Supports reducing unnecessary licensing barriers to employment.",
        "plus_score": 5,
        "minus_score": -3,
        "consensus_pct": "~95%",
        "consensus_source": "Brookings/AEA",
    },
    {
        "id": 10,
        "name": "Oppose farm subsidies / corporate welfare",
        "description": "Willingness to cut agricultural subsidies or oppose industry-specific bailouts.",
        "what_counts": "Willing to cut ag subsidies or oppose industry-specific bailouts/carve-outs.",
        "plus_score": 5,
        "minus_score": -3,
        "consensus_pct": "~85%",
        "consensus_source": "AEA",
    },
    {
        "id": 11,
        "name": "Pigouvian taxes (pollution levies, sugar tax)",
        "description": "Support for taxing negative externalities beyond just carbon.",
        "what_counts": "Supports taxing negative externalities beyond just carbon.",
        "plus_score": 5,
        "minus_score": -2,
        "consensus_pct": "~90%",
        "consensus_source": "IGM",
    },
    {
        "id": 12,
        "name": "EITC / wage subsidy over mandates",
        "description": "Preference for wage subsidies over minimum wage mandates as primary poverty intervention.",
        "what_counts": "Prefers wage subsidies to minimum wage hikes as primary poverty intervention.",
        "plus_score": 5,
        "minus_score": -2,
        "consensus_pct": "~88%",
        "consensus_source": "AEA",
    },
    {
        "id": 13,
        "name": "Land value tax (Georgism)",
        "description": "Support for shifting property tax burden toward land value.",
        "what_counts": "Support for shifting property tax burden toward land value; LVT-adjacent bill co-sponsorship.",
        "plus_score": 4,
        "minus_score": -1,
        "consensus_pct": "~82%",
        "consensus_source": "theoretical",
    },
    {
        "id": 14,
        "name": "Drug decriminalization / legalization",
        "description": "Support for federal cannabis legalization and harm-reduction framework.",
        "what_counts": "Federal cannabis legalization; harm-reduction framework over criminalization.",
        "plus_score": 4,
        "minus_score": -2,
        "consensus_pct": "~80%",
        "consensus_source": "expert",
    },
    {
        "id": 15,
        "name": "UBI / negative income tax / cash transfers",
        "description": "Support for direct cash transfers as primary social policy.",
        "what_counts": "Co-sponsorship or public support for direct cash transfers as primary social policy.",
        "plus_score": 4,
        "minus_score": -1,
        "consensus_pct": "~70%",
        "consensus_source": "mixed",
    },
    {
        "id": 16,
        "name": "Criminal justice reform",
        "description": "Support for ending mandatory minimums, reducing incarceration, police accountability.",
        "what_counts": "Ending mandatory minimums, reducing incarceration, police accountability.",
        "plus_score": 3,
        "minus_score": -2,
        "consensus_pct": "~75%",
        "consensus_source": "expert",
    },
    {
        "id": 17,
        "name": "Public R&D investment",
        "description": "Strong support for NIH, NSF, ARPA-E, and basic research funding.",
        "what_counts": "Strong support for NIH, NSF, ARPA-E, basic research funding.",
        "plus_score": 3,
        "minus_score": -2,
        "consensus_pct": "~75%",
        "consensus_source": "AEA",
    },
    {
        "id": 18,
        "name": "Means-testing for entitlements",
        "description": "Openness to income-based targeting for some transfer programs.",
        "what_counts": "Open to income-based targeting for some transfer programs.",
        "plus_score": 3,
        "minus_score": -1,
        "consensus_pct": "~65%",
        "consensus_source": "AEA",
    },
    {
        "id": 19,
        "name": "Sector-specific deregulation",
        "description": "Support for targeted deregulation in housing, energy, telecom — not blanket deregulation.",
        "what_counts": "Housing, energy permitting, telecom — not blanket deregulation.",
        "plus_score": 3,
        "minus_score": -1,
        "consensus_pct": "varies",
        "consensus_source": "varies",
    },
    {
        "id": 20,
        "name": "Charter school openness",
        "description": "Support for charter school expansion (not religious vouchers).",
        "what_counts": "Supports charter expansion — not religious vouchers.",
        "plus_score": 2,
        "minus_score": -1,
        "consensus_pct": "~60%",
        "consensus_source": "IGM",
    },
]

DISQUALIFIERS = [
    {
        "id": 1,
        "name": "Party affiliation",
        "description": "Member is Republican or caucuses with the GOP.",
        "failure_trigger": "Is Republican or caucuses with GOP",
    },
    {
        "id": 2,
        "name": "Trans rights",
        "description": "Member opposes or hedges on transgender rights.",
        "failure_trigger": "Opposes or hedges on trans rights",
    },
    {
        "id": 3,
        "name": "Same-sex marriage",
        "description": "Member opposes or hedges on same-sex marriage.",
        "failure_trigger": "Opposes or hedges on same-sex marriage",
    },
    {
        "id": 4,
        "name": "Abortion rights",
        "description": "Member opposes or hedges on abortion rights (post-2015 positions).",
        "failure_trigger": "Opposes or hedges on abortion rights (post-2015 positions)",
    },
    {
        "id": 5,
        "name": "Universal healthcare",
        "description": "Member opposes both single payer and robust public option.",
        "failure_trigger": "Opposes both single payer and robust public option",
    },
    {
        "id": 6,
        "name": "Voting rights",
        "description": "Member voted against major voting rights legislation.",
        "failure_trigger": "Voted against major voting rights legislation",
    },
]


def seed_all(db: Session) -> None:
    for policy_data in POLICIES:
        existing = db.get(Policy, policy_data["id"])
        if existing:
            for key, value in policy_data.items():
                setattr(existing, key, value)
        else:
            db.add(Policy(**policy_data))

    for disq_data in DISQUALIFIERS:
        existing = db.get(Disqualifier, disq_data["id"])
        if existing:
            for key, value in disq_data.items():
                setattr(existing, key, value)
        else:
            db.add(Disqualifier(**disq_data))

    db.commit()
