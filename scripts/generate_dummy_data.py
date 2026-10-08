import csv
import json
import os
import random
from pathlib import Path

# Fixed random seed for reproducible dummy data
random.seed(42)

CATEGORIES = [
    "Home Cleaning",
    "Plumbing",
    "Electrical Repair",
    "Home Tutoring",
    "Web Design",
    "Photography",
    "Fitness Training",
    "Legal Consultation",
    "Catering",
    "Car Repair",
]

CITIES = ["Jaipur", "Delhi", "Mumbai", "Bengaluru", "Pune", "Hyderabad"]
# Jaipur and Delhi have higher weight
CITY_WEIGHTS = [0.35, 0.30, 0.10, 0.10, 0.08, 0.07]

REMOTE_CATEGORIES = {"Home Tutoring", "Web Design", "Legal Consultation"}

DAYS_OPTIONS = ["Mon-Fri", "Mon-Sat", "Mon-Sun"]

SERVICE_TEMPLATES = {
    "Home Cleaning": [
        ("Deep Home Cleaning", "Comprehensive deep cleaning of 2BHK and 3BHK flats including kitchen and bathroom sanitization."),
        ("Eco-friendly Kitchen Cleaning", "Intensive kitchen cleaning and degreasing with eco-friendly certified agents."),
        ("Bathroom Sanitization Service", "High-pressure steam cleaning and anti-bacterial disinfection for modern bathrooms."),
        ("Sofa and Carpet Shampooing", "Professional fabric sofa and wool carpet wet extraction cleaning."),
        ("Post-Construction Cleanup", "Heavy-duty debris, paint spot removal, and floor scrubbing for newly renovated homes."),
        ("Express Dusting and Mopping", "Quick 2-hour general dusting, vacuuming, and floor mopping service."),
    ],
    "Plumbing": [
        ("Pipeline Leak Detection & Repair", "Acoustic leak detection and swift repair of hidden internal pipelines."),
        ("Emergency Leak Repair", "Rapid response water pipe burst and drainage blockage resolution."),
        ("Emergency Leak Repair", "Swift emergency pipeline and faucet fix by master certified plumbers."),
        ("Bathroom Fitting & Fixture Setup", "Installation of luxury faucets, geysers, shower panels, and sanitaryware."),
        ("Water Tank Cleaning & Maintenance", "Multi-stage automated pressure wash and UV treatment for domestic overhead tanks."),
        ("Drain Unblocking and Descaling", "Heavy mechanical snake clearing of persistent kitchen and storm water drains."),
    ],
    "Electrical Repair": [
        ("Full Home Electrical Inspection", "Thorough wiring audit, earthing test, and circuit breaker health verification."),
        ("Short Circuit & Wiring Repair", "Immediate diagnosis and rewiring for blown fuses, trips, and hazardous sparks."),
        ("Appliance & AC Installation", "Wall mounting, conduit drilling, and electrical wiring for air conditioners and appliances."),
        ("Ceiling Fan & Chandelier Hanging", "Secure ceiling hook installation and balanced motor wiring for lights and fans."),
        ("Inverter & Battery Backup Setup", "Installation and load balancing of home UPS inverters with dual battery banks."),
        ("Smart Switch Automation Retrofit", "Upgrade existing electrical boards with Wi-Fi enabled touch smart switches."),
    ],
    "Home Tutoring": [
        ("Class 10 CBSE Math & Science", "Concept-first tutoring with weekly mock tests and personalized doubt-clearing sessions."),
        ("Class 12 Physics & Chemistry JEE Prep", "Advanced numerical problem solving and exam strategy for competitive engineering exams."),
        ("Spoken English & Communication Coach", "Interactive fluency drills, vocabulary expansion, and accent reduction training."),
        ("Coding for Kids (Python & Scratch)", "Fun gamified programming lessons covering logic, game loops, and algorithms."),
        ("Primary School All-Subjects Tutor", "Gentle foundational guidance in English, Hindi, and basic mathematics for young learners."),
        ("Vocal Music & Classical Harmonium", "Traditional Indian classical vocal riyaz and fundamental keyboard harmonization."),
    ],
    "Web Design": [
        ("Full-Stack Business Website", "Responsive modern Next.js/React web development with SEO optimization and analytics."),
        ("Shopify E-Commerce Store Build", "End-to-end online store design, payment gateway integration, and inventory sync."),
        ("Landing Page UI/UX Redesign", "High-converting modern UI mockup and conversion-focused frontend implementation."),
        ("WordPress Corporate Portal", "Custom WordPress theme, security hardening, and fast content management setup."),
        ("SaaS Web App Dashboard Design", "Figma UI/UX design system and Tailwind CSS component library for web applications."),
        ("Personal Portfolio & Blog Setup", "Sleek personal branding portfolio website with blog CMS and contact integrations."),
    ],
    "Photography": [
        ("Wedding & Pre-Wedding Shoot", "Candid cinematic photography, couple portraits, and color-graded photo album."),
        ("Corporate Event Coverage", "High-resolution corporate seminar, award ceremony, and team profile headshots."),
        ("Studio Product Photography", "Studio strobe lit white-background product shots for Amazon and Shopify catalogues."),
        ("Maternity & Newborn Portraiture", "Gentle indoor photography session capturing tender family milestones."),
        ("Real Estate & Interior Photography", "Wide-angle HDR architectural photography showcasing interior finishes and ambient lighting."),
        ("Fashion & Model Portfolio Shoot", "Editorial outdoor lookbook and creative lifestyle portrait session."),
    ],
    "Fitness Training": [
        ("Personal Weight Loss Coaching", "Calorie-tracked resistance training and customized macro nutrition planning."),
        ("Strength & Hypertrophy Training", "Progressive overload barbell lifting and bodybuilding coaching."),
        ("Yoga & Flexibility Therapy", "Hatha and Vinyasa yoga postures focusing on posture correction and stress relief."),
        ("High-Intensity Functional Bootcamp", "Cardiovascular stamina drills, kettlebell intervals, and agility workouts."),
        ("Senior Citizen Mobility & Balance", "Gentle low-impact joint mobility and balance preservation exercises."),
        ("Post-Injury Physical Rehabilitation", "Kinesiology guided rehabilitation strengthening stabilizing muscle groups."),
    ],
    "Legal Consultation": [
        ("Property Document Legal Verification", "Title search, encumbrance certificate vetting, and sale deed verification."),
        ("Startup Incorporation & Founder Agreement", "Company registration, shareholder agreement drafting, and regulatory compliance advisory."),
        ("Employment Contract & NDA Drafting", "Comprehensive legal review of labor agreements, non-competes, and NDAs."),
        ("Consumer Rights Dispute Advisory", "Legal notice drafting and procedural advice for consumer protection tribunal cases."),
        ("Will & Family Estate Planning", "Discreet drafting of wills, family settlements, and asset succession deeds."),
        ("Intellectual Property & Trademark Filing", "Prior trademark search, objection responses, and class registration filing."),
    ],
    "Catering": [
        ("North Indian Wedding Buffet", "Royal Punjabi buffet spread featuring live tandoor, paneer delicacies, and sweets."),
        ("Corporate Conference Lunch Spread", "Hygienic box lunches and multi-course executive buffet with continental options."),
        ("South Indian Traditional Feast", "Authentic banana leaf meal with sambar, rasam, payasam, and traditional snacks."),
        ("Kids Birthday Party Live Snack Stalls", "Interactive mini-burgers, artisanal pizzas, pasta station, and chocolate fountain."),
        ("Cocktail Party Finger Food & Canapés", "Boutique gourmet hors d'oeuvres, cheese boards, and mocktail mixology."),
        ("High Tea & Evening Snack Box", "Assorted artisanal sandwiches, savory pastries, tea cakes, and masala chai."),
    ],
    "Car Repair": [
        ("Periodic Car General Service", "Engine oil change, oil filter replacement, coolant top-up, and 40-point safety check."),
        ("Brake Pad Replacement & Disc Turning", "Complete brake overhaul, rotor resurfacing, and hydraulic fluid bleeding."),
        ("Car AC Overhaul & Gas Refill", "Compressor inspection, evaporator coil cleaning, and synthetic R134a refrigerant refill."),
        ("Dent Removal & Color Match Painting", "Paintless dent removal and 3-stage polyurethane bake oven spray painting."),
        ("Suspension & Steering Overhaul", "Strut replacement, tie rod bushing change, and laser wheel alignment."),
        ("Car Battery Health Diagnostic & Swap", "Alternator load testing, terminal cleaning, and battery installation with warranty."),
    ],
}

PROVIDER_NAMES = [
    "Apex Solutions", "Urban Hero", "Royal Hands", "Swift Care", "Prime Craft",
    "Elite Pulse", "Heritage Guild", "Metro Works", "QuickFix Services", "Nexus Experts",
    "Zenith Hub", "Golden Touch", "Vanguard Force", "ProActive Team", "Citywide Care",
    "TrueMatch Specialists", "Bright Star", "Alpha Services", "Reliable Assist", "Ace Tech"
]


def pick_city() -> str:
    return random.choices(CITIES, weights=CITY_WEIGHTS, k=1)[0]


def generate_services():
    services = []
    code_counter = 1

    for cat_idx, category in enumerate(CATEGORIES):
        templates = SERVICE_TEMPLATES[category]

        for item_idx in range(6):
            code = f"SVC-{code_counter:03d}"
            name, desc = templates[item_idx]
            provider = random.choice(PROVIDER_NAMES)
            city = pick_city()

            # Remote availability
            if category in REMOTE_CATEGORIES:
                # ~70% remote
                remote = random.random() < 0.70
            else:
                remote = False

            # Price type & range
            if category == "Home Cleaning":
                price_type = "hourly"
                price = round(random.uniform(300, 600), 2)
                min_dur = round(random.uniform(1.0, 2.0), 1)
                max_dur = round(random.uniform(4.0, 8.0), 1)
            elif category == "Plumbing":
                price_type = "hourly"
                price = round(random.uniform(400, 800), 2)
                min_dur = round(random.uniform(1.0, 2.0), 1)
                max_dur = round(random.uniform(4.0, 8.0), 1)
            elif category == "Electrical Repair":
                price_type = "hourly"
                price = round(random.uniform(400, 900), 2)
                min_dur = round(random.uniform(1.0, 2.0), 1)
                max_dur = round(random.uniform(4.0, 8.0), 1)
            elif category == "Home Tutoring":
                price_type = "hourly"
                price = round(random.uniform(300, 1000), 2)
                min_dur = round(random.uniform(1.0, 2.0), 1)
                max_dur = round(random.uniform(4.0, 8.0), 1)
            elif category == "Web Design":
                price_type = "fixed"
                price = round(random.uniform(8000, 40000), 2)
                min_dur = 4.0
                max_dur = 40.0
            elif category == "Photography":
                price_type = "fixed"
                price = round(random.uniform(5000, 25000), 2)
                min_dur = 4.0
                max_dur = 40.0
            elif category == "Fitness Training":
                price_type = "hourly"
                price = round(random.uniform(500, 1500), 2)
                min_dur = round(random.uniform(1.0, 2.0), 1)
                max_dur = round(random.uniform(4.0, 8.0), 1)
            elif category == "Legal Consultation":
                price_type = "hourly"
                price = round(random.uniform(1000, 3000), 2)
                min_dur = round(random.uniform(1.0, 2.0), 1)
                max_dur = round(random.uniform(4.0, 8.0), 1)
            elif category == "Catering":
                price_type = "fixed"
                price = round(random.uniform(6000, 30000), 2)
                min_dur = 4.0
                max_dur = 40.0
            elif category == "Car Repair":
                price_type = "fixed"
                price = round(random.uniform(1500, 12000), 2)
                min_dur = 4.0
                max_dur = 40.0

            rating = round(random.uniform(3.2, 4.9), 1)
            available = True
            available_days = random.choice(DAYS_OPTIONS)

            svc = {
                "code": code,
                "name": name,
                "category": category,
                "description": desc,
                "provider_name": provider,
                "city": city,
                "remote_available": remote,
                "price_type": price_type,
                "price": price,
                "min_duration_hours": min_dur,
                "max_duration_hours": max_dur,
                "available": available,
                "available_days": available_days,
                "rating": rating,
            }
            services.append(svc)
            code_counter += 1

    # Apply Edge Cases:
    # 1. 3 services with empty description
    # Edge case 1: empty description (SVC-006, SVC-024, SVC-042)
    services[5]["description"] = ""
    services[23]["description"] = ""
    services[41]["description"] = ""

    # 2. 2 near-duplicate services (already SVC-008 and SVC-009 have category Plumbing, same name, different providers)
    services[7]["name"] = "Emergency Leak Repair"
    services[7]["provider_name"] = "QuickFix Plumbers"
    services[8]["name"] = "Emergency Leak Repair"
    services[8]["provider_name"] = "Citywide Plumbing Solutions"

    # 3. 2 very expensive services (above 3x category average)
    # Edge case 3: SVC-010 (Plumbing category average is ~600, 3x is 1800 -> set 2800.0)
    services[9]["price"] = 2800.0
    # Edge case 3: SVC-028 (Web Design category average is ~24000, 3x is 72000 -> set 95000.0)
    services[27]["price"] = 95000.0

    # 4. 2 services with narrow duration range (min equals max)
    # Edge case 4: SVC-015 (Electrical Repair, min=2.0, max=2.0)
    services[14]["min_duration_hours"] = 2.0
    services[14]["max_duration_hours"] = 2.0
    # Edge case 4: SVC-033 (Photography, min=6.0, max=6.0)
    services[32]["min_duration_hours"] = 6.0
    services[32]["max_duration_hours"] = 6.0

    # 5. Exactly 6 services with available=false (3 explicit edge cases + 3 additional)
    # Edge case 5: 3 edge cases
    services[2]["available"] = False   # SVC-003 Home Cleaning
    services[19]["available"] = False  # SVC-020 Home Tutoring
    services[37]["available"] = False  # SVC-038 Fitness Training
    # 3 additional to make exactly 6 false
    services[11]["available"] = False  # SVC-012 Plumbing
    services[48]["available"] = False  # SVC-049 Catering
    services[57]["available"] = False  # SVC-058 Car Repair

    return services


def generate_sample_requests():
    return [
        {
            "customer_ref": "REQ-CUST-001",
            "service_needed": "Home deep cleaning for 3BHK flat before Diwali",
            "city": "Jaipur",
            "duration_hours": 4.0,
            "budget": 2500.0,
            "timeline": "this weekend",
            "notes": "Need kitchen and 2 bathrooms scrubbed thoroughly",
            "limit": 5,
            "include_ineligible": False,
        },
        {
            "customer_ref": "REQ-CUST-002",
            "service_needed": "Urgent water pipe burst repair and tap replacement",
            "city": "Delhi",
            "duration_hours": 2.0,
            "budget": 1500.0,
            "timeline": "today",
            "notes": "Main bathroom pipe leaking heavily",
            "limit": 5,
            "include_ineligible": False,
        },
        {
            "customer_ref": "REQ-CUST-003",
            "service_needed": "Online Class 10 CBSE mathematics tutoring",
            "city": "Bengaluru",
            "duration_hours": 3.0,
            "budget": 3000.0,
            "timeline": "flexible",
            "notes": "Remote sessions preferred for algebra and geometry",
            "limit": 5,
            "include_ineligible": False,
        },
        {
            "customer_ref": "REQ-CUST-004",
            "service_needed": "E-commerce store design and Shopify launch",
            "city": "Jaipur",
            "duration_hours": 20.0,
            "budget": 35000.0,
            "timeline": "this month",
            "notes": "Need modern UI and payment gateway setup",
            "limit": 5,
            "include_ineligible": False,
        },
        {
            "customer_ref": "REQ-CUST-005",
            "service_needed": "Electrical short circuit troubleshooting and wiring",
            "city": "Delhi",
            "duration_hours": 2.0,
            "budget": 1600.0,
            "timeline": "urgent",
            "notes": "Tripping MCB in living room",
            "limit": 5,
            "include_ineligible": False,
        },
        {
            "customer_ref": "REQ-CUST-006",
            "service_needed": "Wedding candidate photography and couple shoot",
            "city": "Jaipur",
            "duration_hours": 10.0,
            "budget": 22000.0,
            "timeline": "next week",
            "notes": "Full day coverage with photo album",
            "limit": 5,
            "include_ineligible": False,
        },
        {
            "customer_ref": "REQ-CUST-007",
            "service_needed": "Personal gym trainer for weight loss and diet",
            "city": "Mumbai",
            "duration_hours": 2.0,
            "budget": 2000.0,
            "timeline": "starting tomorrow",
            "notes": "Need home workout and strength conditioning",
            "limit": 5,
            "include_ineligible": False,
        },
        # Edge case request 1: Vague request
        {
            "customer_ref": "REQ-CUST-008",
            "service_needed": "need some help at home",
            "city": "Jaipur",
            "duration_hours": 2.0,
            "budget": 2000.0,
            "timeline": "soon",
            "notes": "Looking for domestic home assistance",
            "limit": 5,
            "include_ineligible": False,
        },
        # Edge case request 2: Very low budget
        {
            "customer_ref": "REQ-CUST-009",
            "service_needed": "Complete car AC gas refill and servicing",
            "city": "Delhi",
            "duration_hours": 5.0,
            "budget": 400.0,  # Below market price
            "timeline": "today",
            "notes": "Cooling is very low",
            "limit": 5,
            "include_ineligible": True,
        },
        # Edge case request 3: City with few providers (Hyderabad or Pune)
        {
            "customer_ref": "REQ-CUST-010",
            "service_needed": "Property document legal verification and deed review",
            "city": "Hyderabad",
            "duration_hours": 2.0,
            "budget": 5000.0,
            "timeline": "this week",
            "notes": "Check encumbrance certificate for flat registration",
            "limit": 5,
            "include_ineligible": False,
        },
    ]


def generate_golden_queries():
    return [
        {
            "id": 1,
            "service_needed": "Deep cleaning of residential apartment kitchen and bathrooms",
            "city": "Jaipur",
            "duration_hours": 3.0,
            "budget": 2500.0,
            "notes": "Scrub kitchen tiles and sanitize bathrooms",
            "relevant_categories": ["Home Cleaning"],
        },
        {
            "id": 2,
            "service_needed": "Sofa fabric shampooing and living room carpet wash",
            "city": "Delhi",
            "duration_hours": 2.0,
            "budget": 1500.0,
            "notes": "Remove stubborn stain spots",
            "relevant_categories": ["Home Cleaning"],
        },
        {
            "id": 3,
            "service_needed": "Fix emergency bathroom drainage choke and leaking pipe",
            "city": "Jaipur",
            "duration_hours": 2.0,
            "budget": 1800.0,
            "notes": "Water is overflowing from drain",
            "relevant_categories": ["Plumbing"],
        },
        {
            "id": 4,
            "service_needed": "New sanitaryware and luxury shower panel installation",
            "city": "Delhi",
            "duration_hours": 3.0,
            "budget": 2500.0,
            "notes": "Modern bathroom tap fittings",
            "relevant_categories": ["Plumbing"],
        },
        {
            "id": 5,
            "service_needed": "Home rewiring and circuit breaker electrical tripping repair",
            "city": "Jaipur",
            "duration_hours": 2.0,
            "budget": 1800.0,
            "notes": "Sparks from main switchboard",
            "relevant_categories": ["Electrical Repair"],
        },
        {
            "id": 6,
            "service_needed": "Ceiling fan installation and smart Wi-Fi switch setup",
            "city": "Delhi",
            "duration_hours": 2.0,
            "budget": 1500.0,
            "notes": "Connect switches to home automation",
            "relevant_categories": ["Electrical Repair"],
        },
        {
            "id": 7,
            "service_needed": "Private tutor for 10th grade CBSE math and science",
            "city": "Jaipur",
            "duration_hours": 2.0,
            "budget": 2000.0,
            "notes": "Focus on arithmetic and physics numericals",
            "relevant_categories": ["Home Tutoring"],
        },
        {
            "id": 8,
            "service_needed": "High school physics coach for engineering JEE entrance",
            "city": "Delhi",
            "duration_hours": 2.0,
            "budget": 2200.0,
            "notes": "Advanced mechanics and electromagnetism coaching",
            "relevant_categories": ["Home Tutoring"],
        },
        {
            "id": 9,
            "service_needed": "Custom responsive corporate website development in Next.js",
            "city": "Jaipur",
            "duration_hours": 20.0,
            "budget": 35000.0,
            "notes": "Fast SEO friendly company landing page",
            "relevant_categories": ["Web Design"],
        },
        {
            "id": 10,
            "service_needed": "Shopify store setup for apparel brand with payments",
            "city": "Bengaluru",
            "duration_hours": 15.0,
            "budget": 30000.0,
            "notes": "Configure payment gateways and product catalogue",
            "relevant_categories": ["Web Design"],
        },
        {
            "id": 11,
            "service_needed": "Traditional wedding photography and candid couple portraits",
            "city": "Jaipur",
            "duration_hours": 12.0,
            "budget": 24000.0,
            "notes": "Full evening reception shoot with album",
            "relevant_categories": ["Photography"],
        },
        {
            "id": 12,
            "service_needed": "Commercial studio product photography for e-commerce catalog",
            "city": "Delhi",
            "duration_hours": 8.0,
            "budget": 15000.0,
            "notes": "Clean white background lighting for cosmetics",
            "relevant_categories": ["Photography"],
        },
        {
            "id": 13,
            "service_needed": "Personal fitness trainer for weight loss and muscle strength",
            "city": "Delhi",
            "duration_hours": 2.0,
            "budget": 2500.0,
            "notes": "Personalized workout and calorie diet guidance",
            "relevant_categories": ["Fitness Training"],
        },
        {
            "id": 14,
            "service_needed": "Morning yoga trainer for flexibility and posture correction",
            "city": "Jaipur",
            "duration_hours": 2.0,
            "budget": 1800.0,
            "notes": "Breathwork and gentle joint mobility",
            "relevant_categories": ["Fitness Training"],
        },
        {
            "id": 15,
            "service_needed": "Legal review of property sale deed and title check",
            "city": "Delhi",
            "duration_hours": 2.0,
            "budget": 5000.0,
            "notes": "Scrutiny of land registry papers and encumbrances",
            "relevant_categories": ["Legal Consultation"],
        },
        {
            "id": 16,
            "service_needed": "Startup legal advice for founders agreement and IP registration",
            "city": "Bengaluru",
            "duration_hours": 2.0,
            "budget": 6000.0,
            "notes": "Drafting shareholder contracts and NDA",
            "relevant_categories": ["Legal Consultation"],
        },
        {
            "id": 17,
            "service_needed": "Royal North Indian wedding dinner buffet with live tandoor",
            "city": "Jaipur",
            "duration_hours": 8.0,
            "budget": 28000.0,
            "notes": "Rich vegetarian feast for 100 guests",
            "relevant_categories": ["Catering"],
        },
        {
            "id": 18,
            "service_needed": "Corporate conference lunch buffet and tea snack boxes",
            "city": "Delhi",
            "duration_hours": 6.0,
            "budget": 18000.0,
            "notes": "Multi-cuisine executive lunch setup",
            "relevant_categories": ["Catering"],
        },
        {
            "id": 19,
            "service_needed": "Periodic car servicing with engine oil swap and brake check",
            "city": "Jaipur",
            "duration_hours": 5.0,
            "budget": 6000.0,
            "notes": "Hatchback periodic maintenance and filter swap",
            "relevant_categories": ["Car Repair"],
        },
        {
            "id": 20,
            "service_needed": "Car air conditioning overhaul and synthetic gas recharge",
            "city": "Delhi",
            "duration_hours": 4.0,
            "budget": 4500.0,
            "notes": "AC cooling coil inspection and leak test",
            "relevant_categories": ["Car Repair"],
        },
    ]


def main():
    data_dir = Path("data")
    data_dir.mkdir(parents=True, exist_ok=True)

    services = generate_services()
    assert len(services) == 60, f"Expected 60 services, got {len(services)}"

    # Check edge cases
    empty_desc_count = sum(1 for s in services if s["description"] == "")
    assert empty_desc_count == 3, f"Expected 3 empty descriptions, got {empty_desc_count}"

    unavail_count = sum(1 for s in services if not s["available"])
    assert unavail_count == 6, f"Expected 6 unavailable services, got {unavail_count}"

    narrow_dur_count = sum(1 for s in services if s["min_duration_hours"] == s["max_duration_hours"])
    assert narrow_dur_count == 2, f"Expected 2 narrow duration services, got {narrow_dur_count}"

    # Write data/services.csv
    csv_file = data_dir / "services.csv"
    fields = [
        "code", "name", "category", "description", "provider_name", "city",
        "remote_available", "price_type", "price", "min_duration_hours",
        "max_duration_hours", "available", "available_days", "rating"
    ]
    with open(csv_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(services)
    print(f"Generated {csv_file} with {len(services)} services.")

    # Write data/services.json
    json_file = data_dir / "services.json"
    with open(json_file, "w", encoding="utf-8") as f:
        json.dump(services, f, indent=2)
    print(f"Generated {json_file} with {len(services)} services.")

    # Write data/sample_requests.json
    sample_requests = generate_sample_requests()
    sample_file = data_dir / "sample_requests.json"
    with open(sample_file, "w", encoding="utf-8") as f:
        json.dump(sample_requests, f, indent=2)
    print(f"Generated {sample_file} with {len(sample_requests)} client forms.")

    # Write data/golden_queries.json
    golden_queries = generate_golden_queries()
    golden_file = data_dir / "golden_queries.json"
    with open(golden_file, "w", encoding="utf-8") as f:
        json.dump(golden_queries, f, indent=2)
    print(f"Generated {golden_file} with {len(golden_queries)} evaluation queries.")


if __name__ == "__main__":
    main()
