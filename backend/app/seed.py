"""
Demo seed script for EatGood.

Creates a realistic, ready-to-present VTU demo dataset:
- 1 demo PG: "Sri Sai Comforts PG" (join code: EG-DEMO26)
- 1 owner account: owner@eatgood.demo / Owner@123
- 20 approved residents with realistic Indian names
  (demo resident: ananya@eatgood.demo / Resident@123)
- 3 pending sign-up requests (so owner sees pending approvals immediately)
- Full 7×4 weekly menu (South & North Indian hostel favorites)
- 14 days of meal ratings with varied star distribution & comments
- 15 complaints across all statuses (open, in_progress, resolved) & categories,
  including a serious hygiene complaint that ALREADY passed its grace period
  so "Escalate to Food Safety Authority" works immediately during the live demo!
- 10 SUS survey responses averaging ~78/100

Run manually from backend/:
    python -m app.seed
"""

from datetime import date, datetime, timedelta, timezone
import json
import random
from sqlalchemy.orm import Session

from app.database import SessionLocal, init_db
from app.models import (
    Complaint,
    ComplaintReply,
    MealRating,
    MenuItem,
    PG,
    SUSSurvey,
    User,
)
from app.routers.sus import calculate_sus_score
from app.security import hash_password

DEMO_PG_CODE = "EG-DEMO26"
DEMO_OWNER_EMAIL = "owner@eatgood.demo"
DEMO_OWNER_PASSWORD = "Owner@123"
DEMO_RESIDENT_EMAIL = "ananya@eatgood.demo"
DEMO_RESIDENT_PASSWORD = "Resident@123"

WEEKLY_MENU = [
    # 0 Monday
    ("Idli, Vada, Sambar & Coconut Chutney", "Rice, Sambar, Rasam, Cabbage Palya, Chapathi", "Masala Tea & Veg Puff", "Chapathi, Dal Tadka, Jeera Rice, Curd"),
    # 1 Tuesday
    ("Masala Dosa & Tomato Chutney", "Lemon Rice, Curd Rice, Aloo Fry, Dal", "Filter Coffee & Banana Bhaji", "Ragi Mudde, Sambar, Rice, Buttermilk"),
    # 2 Wednesday
    ("Rava Upma, Kesari Bath & Chutney", "Rice, Veg Kurma, Chapathi, Papad", "Tea & Onion Pakoda", "Egg Curry / Paneer Curry, Chapathi, Rice"),
    # 3 Thursday
    ("Poha, Boiled Egg / Banana & Tea", "Bisi Bele Bath, Boondi, Curd Rice, Chips", "Coffee & Samosa", "Phulka, Chana Masala, Veg Pulao, Raita"),
    # 4 Friday
    ("Set Dosa & Vegetable Saagu", "Rice, Palak Dal, Bhindi Fry, Chapathi", "Tea & Bread Toast", "Veg Fried Rice, Gobi Manchurian, Soup"),
    # 5 Saturday
    ("Puri, Aloo Sabzi & Chutney", "Tomato Bath, Curd, Drumstick Sambar, Rice", "Coffee & Biscuits", "Chapathi, Mixed Veg Curry, Rice, Rasam"),
    # 6 Sunday
    ("Mysore Masala Dosa & Chutney", "Special Veg Biryani / Chicken Biryani, Raita", "Tea & Cake Slice", "Ghee Rice, Dal Fry, Paneer Butter Masala"),
]
MEAL_KEYS = ["breakfast", "lunch", "snacks", "dinner"]

APPROVED_RESIDENTS = [
    ("Ananya Rao", "ananya@eatgood.demo", "204", "9845011101"),
    ("Karthik Nair", "karthik@eatgood.demo", "102", "9845011102"),
    ("Priya Sharma", "priya@eatgood.demo", "205", "9845011103"),
    ("Rohan Deshmukh", "rohan@eatgood.demo", "103", "9845011104"),
    ("Meera Iyer", "meera@eatgood.demo", "301", "9845011105"),
    ("Arjun Reddy", "arjun@eatgood.demo", "104", "9845011106"),
    ("Kavya Gowda", "kavya@eatgood.demo", "206", "9845011107"),
    ("Siddharth Menon", "siddharth@eatgood.demo", "105", "9845011108"),
    ("Sneha Kulkarni", "sneha@eatgood.demo", "302", "9845011109"),
    ("Vikram Joshi", "vikram@eatgood.demo", "106", "9845011110"),
    ("Divya Hegde", "divya@eatgood.demo", "207", "9845011111"),
    ("Rahul Verma", "rahul@eatgood.demo", "107", "9845011112"),
    ("Pooja Patil", "pooja@eatgood.demo", "303", "9845011113"),
    ("Aditya Shetty", "aditya@eatgood.demo", "108", "9845011114"),
    ("Neha Bhat", "neha@eatgood.demo", "208", "9845011115"),
    ("Nikhil Gupta", "nikhil@eatgood.demo", "109", "9845011116"),
    ("Shreya Kamath", "shreya@eatgood.demo", "304", "9845011117"),
    ("Pranav Murthy", "pranav@eatgood.demo", "110", "9845011118"),
    ("Aishwarya Pillai", "aishwarya@eatgood.demo", "305", "9845011119"),
    ("Varun Kapoor", "varun@eatgood.demo", "111", "9845011120"),
]

PENDING_RESIDENTS = [
    ("Tanvi Shenoy", "tanvi.pending@eatgood.demo", "306", "9845022201"),
    ("Harshvardhan Naik", "harsh.pending@eatgood.demo", "112", "9845022202"),
    ("Ritu Agarwal", "ritu.pending@eatgood.demo", "307", "9845022203"),
]

RATING_COMMENTS = {
    5: ["Really tasty and served hot!", "Best meal this week.", "Loved the seasoning today.", None],
    4: ["Good overall, fresh and filling.", "Tasty sambar, decent portion.", None, None],
    3: ["Average today, could use less oil.", "Okayish, slightly cold.", None],
    2: ["Dal was watery and chapathi was dry.", "Too salty today.", "Ran out of chutney early."],
    1: ["Rice tasted stale.", "Table area wasn't clean during meal."],
}


def seed_demo_data(db: Session, reset: bool = False) -> dict:
    """Populate the database with EatGood demo data. Returns a summary dict."""
    existing_pg = db.query(PG).filter(PG.join_code == DEMO_PG_CODE).first()
    if existing_pg and not reset:
        return {"status": "already_seeded", "pg_name": existing_pg.name, "join_code": existing_pg.join_code}

    if existing_pg and reset:
        db.delete(existing_pg)
        db.commit()

    # Deterministic RNG so demo charts look great every single reset
    rng = random.Random(42)
    now = datetime.now(timezone.utc)
    today = date.today()

    pg = PG(
        name="Sri Sai Comforts PG",
        address="12th Main, BTM Layout 2nd Stage, Bengaluru, Karnataka 560076",
        join_code=DEMO_PG_CODE,
        join_code_expires_at=None,
    )
    db.add(pg)
    db.flush()

    owner = User(
        pg_id=pg.id,
        name="Ramesh Kumar",
        email=DEMO_OWNER_EMAIL,
        phone="9845000001",
        password_hash=hash_password(DEMO_OWNER_PASSWORD),
        role="owner",
        status="active",
    )
    db.add(owner)

    # Pre-hash resident password once so seeding 23 users stays super fast (<0.5s)
    res_pw_hash = hash_password(DEMO_RESIDENT_PASSWORD)
    residents: list[User] = []
    for name, email, room, phone in APPROVED_RESIDENTS:
        u = User(
            pg_id=pg.id,
            name=name,
            email=email,
            phone=phone,
            room_number=room,
            password_hash=res_pw_hash,
            role="resident",
            status="active",
            created_at=now - timedelta(days=rng.randint(15, 60)),
        )
        db.add(u)
        residents.append(u)

    for name, email, room, phone in PENDING_RESIDENTS:
        db.add(
            User(
                pg_id=pg.id,
                name=name,
                email=email,
                phone=phone,
                room_number=room,
                password_hash=res_pw_hash,
                role="resident",
                status="pending",
                created_at=now - timedelta(hours=rng.randint(2, 36)),
            )
        )
    db.flush()

    # Weekly menu (7 × 4)
    for day_idx, meals in enumerate(WEEKLY_MENU):
        for meal_idx, text in enumerate(meals):
            db.add(
                MenuItem(
                    pg_id=pg.id,
                    day_of_week=day_idx,
                    meal_type=MEAL_KEYS[meal_idx],
                    items_text=text,
                )
            )

    # 14 days of realistic meal ratings (slightly improving trend in recent days)
    ratings_count = 0
    for offset in range(13, -1, -1):
        d = today - timedelta(days=offset)
        # Skip a couple of meals on "today" for Ananya so she can still rate live in demo!
        chosen_residents = rng.sample(residents, k=rng.randint(7, 11))
        for res in chosen_residents:
            for meal in MEAL_KEYS:
                if offset == 0 and res.email == DEMO_RESIDENT_EMAIL and meal in {"lunch", "dinner"}:
                    continue
                if rng.random() > 0.42:
                    continue
                # Slight dip around day -5..-4 (hygiene complaints), improvement afterwards
                if offset in (5, 4):
                    stars = rng.choices([1, 2, 3, 4, 5], weights=[10, 22, 32, 24, 12])[0]
                elif offset <= 2:
                    stars = rng.choices([1, 2, 3, 4, 5], weights=[3, 8, 22, 40, 27])[0]
                else:
                    stars = rng.choices([1, 2, 3, 4, 5], weights=[5, 12, 28, 35, 20])[0]

                comment = rng.choice(RATING_COMMENTS[stars])
                db.add(
                    MealRating(
                        pg_id=pg.id,
                        resident_id=res.id,
                        menu_date=d,
                        meal_type=meal,
                        stars=stars,
                        comment=comment,
                        created_at=now - timedelta(days=offset, hours=rng.randint(1, 10)),
                    )
                )
                ratings_count += 1

    # 15 complaints across all statuses & categories
    # Complaint #1 (owned by Ananya): serious hygiene, notice sent 30h ago, grace ended 6h ago -> UNLOCKED!
    esc_complaint = Complaint(
        pg_id=pg.id,
        resident_id=residents[0].id,
        category="hygiene",
        severity="serious",
        description=(
            "Observed cockroaches near the cooked rice vessels and uncovered drinking "
            "water drum inside the mess kitchen during dinner service."
        ),
        status="open",
        created_at=now - timedelta(days=4, hours=6),
        owner_notice_sent_at=now - timedelta(hours=30),
        grace_period_ends_at=now - timedelta(hours=6),
        updated_at=now - timedelta(hours=30),
    )
    db.add(esc_complaint)
    db.flush()
    db.add(
        ComplaintReply(
            complaint_id=esc_complaint.id,
            author_id=owner.id,
            message="We saw your complaint and asked the cook to keep lids covered. Pest control is being contacted.",
            created_at=now - timedelta(days=3),
        )
    )
    db.add(
        ComplaintReply(
            complaint_id=esc_complaint.id,
            author_id=residents[0].id,
            message="Thank you, please share when pest control is actually completed — the issue repeated last night.",
            created_at=now - timedelta(hours=31),
        )
    )

    complaint_specs = [
        # Two additional recent hygiene complaints (different residents -> 3+ cluster rule!)
        (1, "hygiene", "minor", "open", 2, None, "Dining tables were sticky and not wiped between dinner batches."),
        (2, "hygiene", "minor", "in_progress", 3, None, "Handwash soap dispenser near the dining sink has been empty for two days."),
        (3, "food_quality", "minor", "open", 1, None, "Chapathis served during Thursday dinner were undercooked inside."),
        (4, "quantity", "minor", "open", 2, None, "Sambar ran out by 1:45 PM for late lunch batch."),
        (5, "service", "minor", "in_progress", 2, None, "Breakfast counter opened 25 minutes late on Wednesday."),
        (6, "food_quality", "minor", "in_progress", 4, None, "Curd tasted too sour during Tuesday lunch."),
        (7, "other", "minor", "open", 1, None, "Fan above the right-side dining table makes loud noise."),
        # 7 resolved complaints with realistic resolution times (avg ~18–26 hours)
        (8, "food_quality", "minor", "resolved", 6, 16, "Idli batter tasted overly fermented on Monday morning."),
        (9, "hygiene", "minor", "resolved", 8, 22, "Steel plates had water spots and oil residue after washing."),
        (10, "quantity", "minor", "resolved", 9, 12, "Evening tea cups were only half-filled during rush hour."),
        (11, "service", "minor", "resolved", 10, 30, "Water cooler filter light was blinking red all weekend."),
        (12, "food_quality", "minor", "resolved", 11, 20, "Upma had too much salt compared to usual."),
        (13, "other", "minor", "resolved", 12, 18, "Weekly menu notice board was not updated since last month."),
        (14, "quantity", "minor", "resolved", 13, 24, "Only one banana given during Saturday breakfast despite fee notice."),
    ]
    for res_idx, cat, sev, stat, days_ago, res_hours, desc in complaint_specs:
        created = now - timedelta(days=days_ago, hours=rng.randint(1, 5))
        resolved = created + timedelta(hours=res_hours) if res_hours is not None else None
        c = Complaint(
            pg_id=pg.id,
            resident_id=residents[res_idx].id,
            category=cat,
            severity=sev,
            description=desc,
            status=stat,
            created_at=created,
            resolved_at=resolved,
            updated_at=resolved or created,
        )
        db.add(c)
        db.flush()
        if stat == "resolved":
            db.add(
                ComplaintReply(
                    complaint_id=c.id,
                    author_id=owner.id,
                    message="Thanks for letting us know! We have fixed this with the kitchen team.",
                    created_at=resolved - timedelta(hours=1),
                )
            )
        elif stat == "in_progress":
            db.add(
                ComplaintReply(
                    complaint_id=c.id,
                    author_id=owner.id,
                    message="Noted — we are working on this today.",
                    created_at=created + timedelta(hours=6),
                )
            )

    # 10 realistic SUS survey responses (avg ~78/100)
    sus_answer_sets = [
        [4, 2, 5, 1, 4, 2, 5, 2, 4, 1],  # 85.0
        [4, 2, 4, 2, 4, 2, 4, 2, 4, 2],  # 75.0
        [5, 1, 4, 2, 4, 2, 5, 1, 4, 2],  # 85.0
        [4, 2, 4, 1, 4, 2, 4, 2, 3, 2],  # 75.0
        [3, 2, 4, 2, 4, 2, 4, 2, 4, 2],  # 72.5
        [4, 2, 5, 2, 4, 1, 4, 2, 4, 2],  # 80.0
        [5, 2, 4, 2, 4, 2, 4, 1, 5, 2],  # 82.5
        [4, 3, 4, 2, 3, 2, 4, 2, 4, 2],  # 70.0
        [4, 2, 4, 2, 5, 2, 4, 2, 4, 1],  # 80.0
        [4, 2, 4, 2, 4, 3, 4, 2, 3, 2],  # 70.0
    ]
    # Note: residents[0] (Ananya) hasn't submitted SUS yet so she can fill it live during demo!
    for i, answers in enumerate(sus_answer_sets, start=1):
        db.add(
            SUSSurvey(
                pg_id=pg.id,
                resident_id=residents[i].id,
                answers_json=json.dumps(answers),
                score=calculate_sus_score(answers),
                created_at=now - timedelta(days=rng.randint(1, 6)),
            )
        )

    db.commit()
    return {
        "status": "seeded",
        "pg_name": pg.name,
        "join_code": pg.join_code,
        "residents": len(residents),
        "pending_requests": len(PENDING_RESIDENTS),
        "ratings": ratings_count,
        "complaints": len(complaint_specs) + 1,
        "sus_responses": len(sus_answer_sets),
    }


def main():
    from app.config import get_settings

    db_url = get_settings().database_url
    db_scheme = db_url.split(":", 1)[0] if ":" in db_url else "unknown"
    print(f"Seeding EatGood demo data into database backend: {db_scheme}")

    init_db()
    db = SessionLocal()
    try:
        summary = seed_demo_data(db, reset=True)
        print("EatGood demo data ready:", summary)
        print(f"Owner login   : {DEMO_OWNER_EMAIL} / {DEMO_OWNER_PASSWORD}")
        print(f"Resident login: {DEMO_RESIDENT_EMAIL} / {DEMO_RESIDENT_PASSWORD}")
        print(f"PG Join Code  : {DEMO_PG_CODE}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
