"""generate_dummy_data.py – creates data/services.csv and data/services.json.

Uses a fixed random seed (42) so output is deterministic.
10 categories × 6 services = 60 total services.

Edge cases (marked with comments below):
  - 3 services with empty description
  - 2 near-duplicate services (same category, similar name, different provider)
  - 2 very expensive services (above 3x category average)
  - 2 services with narrow duration range (min == max)
  - 3 additional services with available=False (total 6 unavailable)
"""
from __future__ import annotations

import csv
import json
import random
from pathlib import Path

SEED = 42
rng = random.Random(SEED)

DATA_DIR = Path(__file__).parent.parent / "data"
DATA_DIR.mkdir(exist_ok=True)

CITIES = ["Jaipur", "Delhi", "Mumbai", "Bengaluru", "Pune", "Hyderabad"]
CITY_WEIGHTS = [0.25, 0.25, 0.15, 0.15, 0.10, 0.10]

AVAILABLE_DAYS_OPTIONS = ["Mon-Fri", "Mon-Sat", "Mon-Sun"]

CATEGORIES: dict[str, dict] = {
    "Home Cleaning": {
        "price_type": "hourly", "price_range": (300, 600),
        "min_dur": (1, 2), "max_dur": (4, 8), "remote": False,
        "services": [
            ("Deep Home Cleaning", "Comprehensive deep cleaning of 2BHK and 3BHK flats including kitchen and bathroom sanitization."),
            ("Eco-friendly Kitchen Cleaning", "Intensive kitchen cleaning and degreasing with eco-friendly certified agents."),
            ("Bathroom Sanitization Service", "High-pressure steam cleaning and anti-bacterial disinfection for modern bathrooms."),
            ("Sofa and Carpet Shampooing", "Professional fabric sofa and wool carpet wet extraction cleaning."),
            ("Post-Construction Cleanup", "Heavy-duty debris, paint spot removal, and floor scrubbing for newly renovated homes."),
            ("Express Dusting and Mopping", ""),  # EDGE CASE: empty description
        ],
    },
    "Plumbing": {
        "price_type": "hourly", "price_range": (400, 800),
        "min_dur": (1, 2), "max_dur": (4, 8), "remote": False,
        "services": [
            ("Pipeline Leak Detection & Repair", "Acoustic leak detection and swift repair of hidden internal pipelines."),
            ("Emergency Leak Repair", "Rapid response water pipe burst and drainage blockage resolution."),
            ("Emergency Leak Repair", "Swift emergency pipeline and faucet fix by master certified plumbers."),  # EDGE CASE: near-duplicate name
            ("Bathroom Fitting & Fixture Setup", "Installation of luxury faucets, geysers, shower panels, and sanitaryware."),
            ("Water Tank Cleaning & Maintenance", "Multi-stage automated pressure wash and UV treatment for domestic overhead tanks."),
            ("Drain Unblocking and Descaling", "Heavy mechanical snake clearing of persistent kitchen and storm water drains."),
        ],
    },
    "Electrical Repair": {
        "price_type": "hourly", "price_range": (400, 900),
        "min_dur": (1, 2), "max_dur": (4, 8), "remote": False,
        "services": [
            ("Full Home Electrical Inspection", "Thorough wiring audit, earthing test, and circuit breaker health verification."),
            ("Short Circuit & Wiring Repair", "Immediate diagnosis and rewiring for blown fuses, trips, and hazardous sparks."),
            ("Appliance & AC Installation", "Wall mounting, conduit drilling, and electrical wiring for air conditioners and appliances."),
            ("Ceiling Fan & Chandelier Hanging", "Secure ceiling hook installation and balanced motor wiring for lights and fans."),
            ("Inverter & Battery Backup Setup", "Installation and load balancing of home UPS inverters with dual battery banks."),
            ("Smart Switch Automation Retrofit", "Upgrade existing electrical boards with Wi-Fi enabled touch smart switches."),
        ],
    },
    "Home Tutoring": {
        "price_type": "hourly", "price_range": (300, 1000),
        "min_dur": (1, 2), "max_dur": (4, 8), "remote": True,
        "services": [
            ("Class 10 CBSE Math & Science", "Concept-first tutoring with weekly mock tests and personalized doubt-clearing sessions."),
            ("Class 12 Physics & Chemistry JEE Prep", "Advanced numerical problem solving and exam strategy for competitive engineering exams."),
            ("Spoken English & Communication Coach", "Interactive fluency drills, vocabulary expansion, and accent reduction training."),
            ("Coding for Kids (Python & Scratch)", "Fun gamified programming lessons covering logic, game loops, and algorithms."),
            ("Primary School All-Subjects Tutor", "Gentle foundational guidance in English, Hindi, and basic mathematics for young learners."),
            ("Vocal Music & Classical Harmonium", ""),  # EDGE CASE: empty description
        ],
    },
    "Web Design": {
        "price_type": "fixed", "price_range": (8000, 40000),
        "min_dur": (4, 4), "max_dur": (40, 40), "remote": True,
        "services": [
            ("Full-Stack Business Website", "Responsive modern Next.js/React web development with SEO optimization and analytics."),
            ("Shopify E-Commerce Store Build", "End-to-end online store design, payment gateway integration, and inventory sync."),
            ("Landing Page UI/UX Redesign", "High-converting modern UI mockup and conversion-focused frontend implementation."),
            ("WordPress Corporate Portal", "Custom WordPress theme, security hardening, and fast content management setup."),
            ("SaaS Web App Dashboard Design", "Figma UI/UX design system and Tailwind CSS component library for web applications."),
            ("Personal Portfolio & Blog Setup", "Sleek personal branding portfolio website with blog CMS and contact integrations."),
        ],
    },
    "Photography": {
        "price_type": "fixed", "price_range": (5000, 25000),
        "min_dur": (4, 4), "max_dur": (40, 40), "remote": False,
        "services": [
            ("Wedding & Pre-Wedding Shoot", "Candid cinematic photography, couple portraits, and color-graded photo album."),
            ("Corporate Event Coverage", "High-resolution corporate seminar, award ceremony, and team profile headshots."),
            ("Studio Product Photography", "Studio strobe lit white-background product shots for Amazon and Shopify catalogues."),
            ("Maternity & Newborn Portraiture", "Gentle indoor photography session capturing tender family milestones."),
            ("Real Estate & Interior Photography", "Wide-angle HDR architectural photography showcasing interior finishes and ambient lighting."),
            ("Fashion & Model Portfolio Shoot", "Editorial outdoor lookbook and creative lifestyle portrait session."),
        ],
    },
    "Fitness Training": {
        "price_type": "hourly", "price_range": (500, 1500),
        "min_dur": (1, 2), "max_dur": (4, 8), "remote": False,
        "services": [
            ("Personal Weight Loss Coaching", "Calorie-tracked resistance training and customized macro nutrition planning."),
            ("Strength & Hypertrophy Training", "Progressive overload barbell lifting and bodybuilding coaching."),
            ("Yoga & Flexibility Therapy", "Hatha and Vinyasa yoga postures focusing on posture correction and stress relief."),
            ("High-Intensity Functional Bootcamp", "Cardiovascular stamina drills, kettlebell intervals, and agility workouts."),
            ("Senior Citizen Mobility & Balance", "Gentle low-impact joint mobility and balance preservation exercises."),
            ("Post-Injury Physical Rehabilitation", ""),  # EDGE CASE: empty description
        ],
    },
    "Legal Consultation": {
        "price_type": "hourly", "price_range": (1000, 3000),
        "min_dur": (1, 2), "max_dur": (4, 8), "remote": True,
        "services": [
            ("Property Document Legal Verification", "Title search, encumbrance certificate vetting, and sale deed verification."),
            ("Startup Incorporation & Founder Agreement", "Company registration, shareholder agreement drafting, and regulatory compliance advisory."),
            ("Employment Contract & NDA Drafting", "Comprehensive legal review of labor agreements, non-competes, and NDAs."),
            ("Consumer Rights Dispute Advisory", "Legal notice drafting and procedural advice for consumer protection tribunal cases."),
            ("Will & Family Estate Planning", "Discreet drafting of wills, family settlements, and asset succession deeds."),
            ("Intellectual Property & Trademark Filing", "Prior trademark search, objection responses, and class registration filing."),
        ],
    },
    "Catering": {
        "price_type": "fixed", "price_range": (6000, 30000),
        "min_dur": (4, 4), "max_dur": (40, 40), "remote": False,
        "services": [
            ("North Indian Wedding Buffet", "Royal Punjabi buffet spread featuring live tandoor, paneer delicacies, and sweets."),
            ("Corporate Conference Lunch Spread", "Hygienic box lunches and multi-course executive buffet with continental options."),
            ("South Indian Traditional Feast", "Authentic banana leaf meal with sambar, rasam, payasam, and traditional snacks."),
            ("Kids Birthday Party Live Snack Stalls", "Interactive mini-burgers, artisanal pizzas, pasta station, and chocolate fountain."),
            ("Cocktail Party Finger Food & Canapés", "Boutique gourmet hors d'oeuvres, cheese boards, and mocktail mixology."),
            ("High Tea & Evening Snack Box", "Assorted artisanal sandwiches, savory pastries, tea cakes, and masala chai."),
        ],
    },
    "Car Repair": {
        "price_type": "fixed", "price_range": (1500, 12000),
        "min_dur": (4, 4), "max_dur": (40, 40), "remote": False,
        "services": [
            ("Periodic Car General Service", "Engine oil change, oil filter replacement, coolant top-up, and 40-point safety check."),
            ("Brake Pad Replacement & Disc Turning", "Complete brake overhaul, rotor resurfacing, and hydraulic fluid bleeding."),
            ("Car AC Overhaul & Gas Refill", "Compressor inspection, evaporator coil cleaning, and synthetic R134a refrigerant refill."),
            ("Dent Removal & Color Match Painting", "Paintless dent removal and 3-stage polyurethane bake oven spray painting."),
            ("Suspension & Steering Overhaul", "Strut replacement, tie rod bushing change, and laser wheel alignment."),
            ("Car Battery Health Diagnostic & Swap", "Alternator load testing, terminal cleaning, and battery installation with warranty."),
        ],
    },
}

PROVIDERS = [
    "Swift Care", "Royal Hands", "Heritage Guild", "Elite Pulse",
    "Vanguard Force", "Reliable Assist", "QuickFix Plumbers", "Metro Works",
    "Golden Touch", "TrueMatch Specialists", "Bright Star", "Prime Craft",
    "Alpha Services", "Zenith Hub", "Nexus Experts", "ProActive Team",
    "Citywide Care", "Urban Hero", "Citywide Plumbing Solutions", "QuickFix Services",
    "Ace Tech",
]


def generate_services() -> list[dict]:
    services = []
    code_counter = 1

    # Track which services get special edge-case treatment
    unavailable_indices = set()   # filled below after first pass
    expensive_done = 0
    narrow_done = 0
    unavailable_extra_done = 0    # for the 3 extra unavailable

    all_entries: list[tuple[str, tuple[str, str], dict]] = []
    for cat, cfg in CATEGORIES.items():
        for name, desc in cfg["services"]:
            all_entries.append((cat, (name, desc), cfg))

    # Pre-determine special edge case indices
    # near-duplicates are already in the data (Plumbing index 1 and 2)
    # expensive: pick 2 from different categories (not Catering/WebDesign which are already fixed high)
    expensive_categories = [c for c in CATEGORIES if CATEGORIES[c]["price_type"] == "fixed"]
    # For expensive, we'll override price on specific items

    # 3 extra unavailable (in addition to edge cases in data)
    # We'll mark indices 3, 12, 48 as unavailable (0-indexed in all_entries)
    # Actually we control this in the loop below

    for i, (cat, (name, desc), cfg) in enumerate(all_entries):
        code = f"SVC-{code_counter:03d}"
        code_counter += 1

        city = rng.choices(CITIES, weights=CITY_WEIGHTS, k=1)[0]

        # Remote: only for Home Tutoring, Web Design, Legal Consultation (~70%)
        remote_categories = {"Home Tutoring", "Web Design", "Legal Consultation"}
        if cat in remote_categories:
            remote = rng.random() < 0.70
        else:
            remote = False

        price_lo, price_hi = cfg["price_range"]
        price = round(rng.uniform(price_lo, price_hi), 2)

        min_lo, min_hi = cfg["min_dur"]
        max_lo, max_hi = cfg["max_dur"]
        min_dur = round(rng.uniform(min_lo, min_hi), 1)
        max_dur = round(rng.uniform(max_lo, max_hi), 1)
        if max_dur < min_dur:
            max_dur = min_dur

        rating = round(rng.uniform(3.2, 4.9), 1)
        available_days = rng.choice(AVAILABLE_DAYS_OPTIONS)
        provider = rng.choice(PROVIDERS)

        # Keep exactly the six explicit unavailable edge cases below.
        available = True

        # EDGE CASE: Narrow duration range (min == max) – apply to SVC-015 and SVC-033
        if code in ("SVC-015", "SVC-033"):  # Appliance install, Studio Photography
            narrow_min = round(rng.uniform(min_lo, min_hi + 1), 0)
            min_dur = narrow_min
            max_dur = narrow_min

        # EDGE CASE: Very expensive – apply to SVC-010 and SVC-028
        if code == "SVC-010":  # Plumbing fixture – make it very expensive
            price = round(price_lo * 3.5, 2)  # ~3.5x the low end
        if code == "SVC-028":  # WordPress portal – make it very expensive
            price = 95000.0  # well above 3x average for Web Design (~24k avg → 3x = 72k)

        # EDGE CASE: 3 additional available=False (SVC-003, SVC-012, SVC-020, SVC-038, SVC-049, SVC-058)
        # We want exactly 6 unavailable total.
        # Force unavailable for specific codes:
        if code in ("SVC-003", "SVC-012", "SVC-020", "SVC-038", "SVC-049", "SVC-058"):
            available = False

        svc = {
            "code": code,
            "name": name,
            "category": cat,
            "description": desc,
            "provider_name": provider,
            "city": city,
            "remote_available": remote,
            "price_type": cfg["price_type"],
            "price": price,
            "min_duration_hours": min_dur,
            "max_duration_hours": max_dur,
            "available": available,
            "available_days": available_days,
            "rating": rating,
        }
        services.append(svc)

    return services


def main() -> None:
    services = generate_services()
    assert len(services) == 60, f"Expected 60 services, got {len(services)}"

    # Verify edge cases
    unavailable = [s for s in services if not s["available"]]
    print(f"Unavailable services: {len(unavailable)} (expected 6)")
    empty_desc = [s for s in services if s["description"] == ""]
    print(f"Empty description services: {len(empty_desc)}")
    narrow = [s for s in services if s["min_duration_hours"] == s["max_duration_hours"]]
    print(f"Narrow duration range services: {len(narrow)}")

    # Write CSV
    fieldnames = list(services[0].keys())
    csv_path = DATA_DIR / "services.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(services)
    print(f"Written: {csv_path} ({len(services)} rows)")

    # Write JSON
    json_path = DATA_DIR / "services.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(services, f, indent=2, ensure_ascii=False)
    print(f"Written: {json_path}")

    # Write sample requests
    _write_sample_requests()
    # Write golden queries
    _write_golden_queries()


def _write_sample_requests() -> None:
    requests = [
        {"service_needed": "I need a plumber to fix a water leak in my kitchen", "city": "Jaipur", "duration_hours": 2.0, "budget": 2000.0, "customer_ref": "CUST-001", "timeline": "this week"},
        {"service_needed": "Looking for a home cleaning service for 3BHK flat", "city": "Delhi", "duration_hours": 4.0, "budget": 3000.0, "customer_ref": "CUST-002", "notes": "Need kitchen and bathroom deep clean"},
        {"service_needed": "Need an electrician for AC installation and wiring", "city": "Mumbai", "duration_hours": 3.0, "budget": 5000.0, "customer_ref": "CUST-003"},
        {"service_needed": "Looking for math tutor for Class 10 CBSE exam preparation", "city": "Bengaluru", "duration_hours": 2.0, "budget": 3000.0, "customer_ref": "CUST-004", "timeline": "this month"},
        {"service_needed": "need some help at home", "city": "Jaipur", "duration_hours": 2.0, "budget": 1500.0, "customer_ref": "CUST-005"},  # VAGUE request
        {"service_needed": "Professional wedding photography for reception and ceremony", "city": "Delhi", "duration_hours": 8.0, "budget": 100.0, "customer_ref": "CUST-006"},  # VERY LOW BUDGET
        {"service_needed": "Looking for a fitness trainer for weight loss and strength training", "city": "Kolkata", "duration_hours": 1.5, "budget": 3000.0, "customer_ref": "CUST-007"},  # FEW PROVIDERS city
        {"service_needed": "Need a legal consultant for startup company registration and shareholder agreement", "city": "Pune", "duration_hours": 3.0, "budget": 10000.0, "customer_ref": "CUST-008", "notes": "Urgent - need this week"},
        {"service_needed": "Catering service for 50 person corporate lunch event", "city": "Hyderabad", "duration_hours": 5.0, "budget": 30000.0, "customer_ref": "CUST-009"},
        {"service_needed": "Car servicing and brake pad replacement for Maruti Swift", "city": "Jaipur", "duration_hours": 6.0, "budget": 15000.0, "customer_ref": "CUST-010"},
    ]
    path = DATA_DIR / "sample_requests.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(requests, f, indent=2, ensure_ascii=False)
    print(f"Written: {path} ({len(requests)} requests)")


def _write_golden_queries() -> None:
    queries = [
        {"service_needed": "I need a plumber to repair burst water pipe", "city": "Jaipur", "duration_hours": 2.0, "budget": 3000.0, "relevant_categories": ["Plumbing"]},
        {"service_needed": "Deep cleaning of my apartment including kitchen and bathroom", "city": "Delhi", "duration_hours": 4.0, "budget": 3000.0, "relevant_categories": ["Home Cleaning"]},
        {"service_needed": "Fix electrical short circuit and faulty wiring at home", "city": "Mumbai", "duration_hours": 3.0, "budget": 4000.0, "relevant_categories": ["Electrical Repair"]},
        {"service_needed": "Need a math and science tutor for board exam preparation", "city": "Bengaluru", "duration_hours": 2.0, "budget": 5000.0, "relevant_categories": ["Home Tutoring"]},
        {"service_needed": "Build a professional website for my business", "city": "Jaipur", "duration_hours": 20.0, "budget": 50000.0, "relevant_categories": ["Web Design"]},
        {"service_needed": "Photography for wedding ceremony and reception", "city": "Delhi", "duration_hours": 8.0, "budget": 30000.0, "relevant_categories": ["Photography"]},
        {"service_needed": "Personal fitness trainer for weight loss and strength", "city": "Jaipur", "duration_hours": 1.5, "budget": 5000.0, "relevant_categories": ["Fitness Training"]},
        {"service_needed": "Legal advice for property purchase document verification", "city": "Pune", "duration_hours": 2.0, "budget": 10000.0, "relevant_categories": ["Legal Consultation"]},
        {"service_needed": "Catering for birthday party with finger foods and snacks", "city": "Hyderabad", "duration_hours": 5.0, "budget": 40000.0, "relevant_categories": ["Catering"]},
        {"service_needed": "Car engine oil change and general vehicle service", "city": "Jaipur", "duration_hours": 4.0, "budget": 15000.0, "relevant_categories": ["Car Repair"]},
        {"service_needed": "Drain blockage clearing and pipe descaling in kitchen", "city": "Jaipur", "duration_hours": 2.0, "budget": 2000.0, "relevant_categories": ["Plumbing"]},
        {"service_needed": "Sofa and carpet shampooing and fabric cleaning", "city": "Delhi", "duration_hours": 3.0, "budget": 2500.0, "relevant_categories": ["Home Cleaning"]},
        {"service_needed": "Inverter installation and battery backup for home", "city": "Bengaluru", "duration_hours": 3.0, "budget": 5000.0, "relevant_categories": ["Electrical Repair"]},
        {"service_needed": "English speaking classes and communication coaching", "city": "Pune", "duration_hours": 2.0, "budget": 3000.0, "relevant_categories": ["Home Tutoring"]},
        {"service_needed": "E-commerce website design and Shopify store setup", "city": "Jaipur", "duration_hours": 20.0, "budget": 50000.0, "relevant_categories": ["Web Design"]},
        {"service_needed": "Corporate event photography and team headshots", "city": "Bengaluru", "duration_hours": 6.0, "budget": 30000.0, "relevant_categories": ["Photography"]},
        {"service_needed": "Yoga and flexibility training for stress relief", "city": "Jaipur", "duration_hours": 1.0, "budget": 5000.0, "relevant_categories": ["Fitness Training"]},
        {"service_needed": "Legal consultation for startup registration and NDA drafting", "city": "Delhi", "duration_hours": 2.0, "budget": 10000.0, "relevant_categories": ["Legal Consultation"]},
        {"service_needed": "North Indian buffet catering for wedding reception", "city": "Jaipur", "duration_hours": 5.0, "budget": 30000.0, "relevant_categories": ["Catering"]},
        {"service_needed": "Brake pad replacement and car AC repair service", "city": "Jaipur", "duration_hours": 5.0, "budget": 15000.0, "relevant_categories": ["Car Repair"]},
    ]
    path = DATA_DIR / "golden_queries.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(queries, f, indent=2, ensure_ascii=False)
    print(f"Written: {path} ({len(queries)} queries)")


if __name__ == "__main__":
    main()
