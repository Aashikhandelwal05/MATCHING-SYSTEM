"""generate_dummy_data.py – creates data/services.csv and data/services.json.

Uses a fixed random seed (42) so output is deterministic.
20 categories × 50 services = 1000 total services.

Edge cases (marked with comments below):
  - 4 near-duplicate services (same category, similar name, different provider)
  - 4 very expensive services (above 3x category average)
  - 4 services with narrow duration range (min == max)
  - 10 services with available=False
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

CITIES = ["Jaipur", "Delhi", "Mumbai", "Bengaluru", "Pune"]

AVAILABLE_DAYS_OPTIONS = ["Mon-Fri", "Mon-Sat", "Mon-Sun", "Tue-Sun", "Wed-Sun"]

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
            ("Window and Glass Panel Cleaning", "Streak-free external and internal window cleaning for high-rise apartments."),
            ("Move-In / Move-Out Cleaning", "Complete end-of-tenancy deep clean including cupboards, fans, and switchboards."),
            ("Express Dusting and Mopping", "Quick dusting, floor sweeping, and wet mopping for apartments, with extra attention to high-touch surfaces and hard-to-reach corners."),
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
            ("Water Purifier Installation", "RO/UV water purifier mounting, pipe connection, and TDS calibration service."),
            ("Bathroom Waterproofing", "Chemical-based crack filling and membrane waterproofing for wet areas."),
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
            ("CCTV Camera Wiring & Installation", "Power-over-ethernet cabling, DVR setup, and remote mobile viewing configuration."),
            ("Solar Panel Wiring & Grid Tie-In", "Safe rooftop solar wiring, inverter connection, earthing, and grid synchronization carried out to applicable electrical standards."),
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
            ("NEET Biology & Chemistry Coaching", "Topic-wise NCERT deep study, previous-year paper analysis, and biology diagram practice."),
            ("German Language for Beginners (A1-B1)", "Structured grammar drills, conversational exercises, and Goethe exam preparation."),
            ("Vocal Music & Classical Harmonium", "One-to-one vocal lessons covering breath control, pitch, raga basics, and harmonium accompaniment for beginner and intermediate learners."),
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
            ("Mobile-First PWA Development", "Progressive web app with offline support, push notifications, and app-store-like UX."),
            ("API Integration & Backend Services", "RESTful API development, third-party webhook setup, and secure data pipeline design."),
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
            ("Food & Restaurant Photography", "Macro and overhead plating shots for menus, food blogs, and social media campaigns."),
            ("Documentary & Street Photography", "Authentic storytelling through candid street frames and event reportage."),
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
            ("Zumba & Dance Fitness Classes", "High-energy Latin dance cardio sessions for all age groups and fitness levels."),
            ("CrossFit & Olympic Lifting Coach", "Technique-focused weightlifting cycles and WOD programming for athletes."),
            ("Post-Injury Physical Rehabilitation", "Guided mobility and strengthening sessions tailored to recovery goals, with progressions adjusted to comfort and clinician guidance."),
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
            ("Divorce & Family Law Consultation", "Sensitive advisory on mutual consent divorce, child custody, and alimony petitions."),
            ("Cyber Crime & Data Privacy Advisory", "Legal guidance on IT Act violations, online fraud complaints, and GDPR compliance."),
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
            ("Vegan & Jain Specialty Menu", "100% plant-based and no-root-vegetable menu curated by certified nutrition chef."),
            ("BBQ & Live Grill Station Setup", "Outdoor charcoal grill setup with marinades, sides, and live chef service."),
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
            ("Tyre Rotation & Wheel Balancing", "Cross-rotation of all four tyres and computerized dynamic wheel balancing."),
            ("Engine Carbon Cleaning & Tune-Up", "Hydrogen de-carbonisation, spark plug replacement, and air filter servicing."),
        ],
    },
    "Interior Design": {
        "price_type": "fixed", "price_range": (15000, 150000),
        "min_dur": (4, 4), "max_dur": (40, 40), "remote": True,
        "services": [
            ("2BHK Modular Kitchen Design", "Space-optimised L-shaped or U-shaped modular kitchen with laminate finish and soft-close fittings."),
            ("Living Room Makeover Package", "Full sofa, curtain, lighting, and feature-wall redesign with 3D visualization."),
            ("Master Bedroom Interior Design", "Wardrobe, false ceiling, mood lighting, and upholstered headboard design package."),
            ("Home Office & Study Room Setup", "Ergonomic furniture selection, cable management, and acoustic panel planning."),
            ("Bathroom Tile & Sanitary Renovation", "Tile layout planning, vanity design, and contractor supervision for full bathroom redo."),
            ("Kids Room Themed Decor", "Fun themed furniture, mural wall painting, storage lofts, and safe play zone planning."),
            ("Open-Plan Living & Dining Design", "Unified space planning for combined living-dining with zoning, lighting, and furniture."),
            ("Villa & Duplex Complete Interior", "End-to-end villa interior planning for room layouts, lighting, storage, finishes, and coordinated furniture, with 3D design previews."),
        ],
    },
    "Pest Control": {
        "price_type": "fixed", "price_range": (1200, 8000),
        "min_dur": (2, 2), "max_dur": (6, 6), "remote": False,
        "services": [
            ("Cockroach Gel Bait Treatment", "Non-messy, odourless gel bait application targeting cockroach harbouring points."),
            ("Bed Bug Heat & Chemical Treatment", "Steam heat treatment combined with residual chemical spray for complete bed bug eradication."),
            ("Termite Pre-Construction Soil Treatment", "Chlorpyrifos soil drenching around foundation before slab casting for long-term protection."),
            ("Termite Post-Construction Drilling", "Targeted chemical injection into wall, floor, and skirting drill points for active termite colonies."),
            ("Annual Home Pest Control Package", "Quarterly visits covering ants, spiders, cockroaches, and general crawling insects."),
            ("Mosquito Fogging & Larvicide Service", "ULV cold fogging and drain larvicide treatment for outdoor and indoor mosquito elimination."),
            ("Rodent Baiting & Exclusion Service", "Rodenticide bait station placement and physical gap-sealing to prevent rat entry."),
            ("Wood Borer Treatment", "Spray and injection treatment for furniture and wooden fixtures against wood borer larvae."),
        ],
    },
    "Event Management": {
        "price_type": "fixed", "price_range": (20000, 200000),
        "min_dur": (4, 4), "max_dur": (40, 40), "remote": False,
        "services": [
            ("Wedding Planning & Coordination", "Full-service wedding management from venue booking to D-day choreography."),
            ("Corporate Annual Day Organizing", "Theme conceptualisation, AV production, anchor booking, and logistics management."),
            ("Birthday Party Decoration & Setup", "Balloon arches, photo booth, custom backdrops, and themed table arrangements."),
            ("Product Launch Event Management", "Venue dressing, press invite coordination, and live social media streaming setup."),
            ("School & College Fest Coordination", "Stage setup, artist management, ticket system, and crowd control planning."),
            ("Baby Shower & Gender Reveal Party", "Pastel décor, game hosting, cake delivery coordination, and favour boxes."),
            ("Conference & Seminar AV Setup", "PA system, LED screen, simultaneous translation booth, and stage lighting rig."),
            ("Destination Wedding Logistics", "Outstation vendor sourcing, guest travel coordination, and multi-day schedule management."),
        ],
    },
    "Salon & Beauty": {
        "price_type": "fixed", "price_range": (500, 8000),
        "min_dur": (1, 1), "max_dur": (4, 4), "remote": False,
        "services": [
            ("Bridal Makeup & Hairstyling", "Airbrush HD bridal makeup with hairstyling, draping assistance, and trial session."),
            ("Men's Hair Cut & Beard Styling", "Modern haircut with precision beard line-up, hot towel shave, and head massage."),
            ("Full Body Waxing & Threading", "Rica wax, strip wax, or sugar wax full-body session with eyebrow and upper lip threading."),
            ("Keratin Hair Smoothening", "Brazilian keratin treatment for frizz-free, straightened hair lasting up to six months."),
            ("Mani-Pedi & Nail Art", "Gel manicure, paraffin pedicure, and custom nail art design session at home."),
            ("Facial & Skin Treatment Package", "Deep cleansing facial, blackhead extraction, and vitamin C brightening mask therapy."),
            ("Hair Colouring & Highlights", "Balayage, ombre, or full head global colour with Loreal/Wella professional products."),
            ("Party Makeup & Hairstyling", "Occasion-ready makeup and hairstyling tailored to the event, outfit, and preferred finish, using professional products and a preparation consultation."),
        ],
    },
    "Mobile & Gadget Repair": {
        "price_type": "fixed", "price_range": (500, 6000),
        "min_dur": (1, 1), "max_dur": (4, 4), "remote": False,
        "services": [
            ("Smartphone Screen Replacement", "OEM or compatible display replacement for all major brands with 30-day warranty."),
            ("Battery Replacement Service", "Genuine battery swap with calibration for iPhones, Samsung, and OnePlus devices."),
            ("Laptop Motherboard Repair", "Component-level soldering repair for laptop motherboard IC failures and power issues."),
            ("Data Recovery & Backup Service", "NAND flash and HDD-level data recovery from broken, water-damaged, or formatted devices."),
            ("Laptop Overheating & Fan Fix", "Thermal paste replacement, fan cleaning, and vent unblocking for overheating laptops."),
            ("Smartwatch Screen & Strap Repair", "Display glass replacement and band fitting for Apple Watch, Garmin, and Fitbit devices."),
            ("Gaming Console Repair (PS/Xbox)", "Disc drive, HDMI port, and controller drift repair for PlayStation and Xbox consoles."),
            ("Tablet & iPad Screen Fix", "Digitizer and LCD replacement for iPad, Samsung Tab, and Lenovo Tab series devices."),
        ],
    },
    "Packers & Movers": {
        "price_type": "fixed", "price_range": (5000, 50000),
        "min_dur": (4, 4), "max_dur": (40, 40), "remote": False,
        "services": [
            ("Local Home Shifting (Within City)", "Bubble wrap packing, loading, transport, and unpacking for within-city household moves."),
            ("Intercity Household Relocation", "GPS-tracked containerized truck shifting from one city to another with insurance cover."),
            ("Office Relocation Service", "Systematic packing of workstations, servers, furniture, and safe office equipment transit."),
            ("Bike & Scooter Transport", "Secure two-wheeler packing with wooden crating and door-to-door intercity delivery."),
            ("Car Transport by Carrier Truck", "Enclosed or open carrier vehicle transport between cities with online tracking."),
            ("Furniture-Only Shifting", "Selective furniture dismantling, wrapping, and reassembly service for partial home moves."),
            ("International Relocation Assistance", "Customs documentation, air freight packing, and destination country liaison services."),
            ("Storage & Warehouse Solutions", "Short-term or long-term secure warehouse storage with inventory tracking access."),
        ],
    },
    "Cooking & Chef Services": {
        "price_type": "hourly", "price_range": (400, 1200),
        "min_dur": (2, 2), "max_dur": (6, 6), "remote": False,
        "services": [
            ("Daily Home Cook (Tiffin Service)", "Morning and evening meal preparation at home with grocery as per customer's list."),
            ("Party Cook for 20-50 Guests", "Multi-dish party cooking at home premises with setup, serving, and cleanup."),
            ("Diet & Nutrition Meal Prep", "Weekly meal prep with calorie-counted healthy recipes as per dietitian's plan."),
            ("Continental & Fusion Chef", "French, Italian, or Asian fusion cooking sessions for dinner parties and special occasions."),
            ("Tandoor & BBQ Cook", "Live tandoor bread baking and BBQ grilling for outdoor parties and garden events."),
            ("Baking & Pastry Chef", "Custom cake, bread, and pastry baking with decoration for events and daily supply."),
            ("Baby & Toddler Nutritious Meal Prep", "Age-appropriate puree, finger food, and mash preparation for infants and toddlers."),
            ("Traditional Regional Cuisine Cook", "Authentic Rajasthani, Bengali, Kashmiri, or Odia home-style cooking on request."),
        ],
    },
    "Security Services": {
        "price_type": "hourly", "price_range": (200, 600),
        "min_dur": (8, 8), "max_dur": (12, 12), "remote": False,
        "services": [
            ("Residential Security Guard", "Trained uniformed guard for 8 or 12 hour day/night shifts at residential society gates."),
            ("Event Security & Crowd Control", "Bouncers and plainclothes security personnel for concerts, weddings, and parties."),
            ("Corporate Office Security", "Armed or unarmed guards for corporate premises with visitor management and CCTV monitoring."),
            ("VIP Personal Protection Officer", "Close protection security trained for high-profile individuals and executives."),
            ("Bank & ATM Security Guard", "Statutory-compliant bank branch and ATM kiosk security with cash-van escort option."),
            ("Fire Safety Warden Service", "Certified fire warden staffing, evacuation drill conduct, and extinguisher inspection."),
            ("Mall & Retail Store Security", "Loss prevention officers and access control staff for retail outlets and malls."),
            ("Night Watchman & Patrol Service", "Periodic foot and vehicle patrol service for residential colonies at night."),
        ],
    },
    "Tutoring & Coaching": {
        "price_type": "hourly", "price_range": (500, 2000),
        "min_dur": (1, 2), "max_dur": (4, 8), "remote": True,
        "services": [
            ("UPSC Civil Services Coaching", "Prelims and Mains strategy, optional subject guidance, and answer writing practice."),
            ("CAT & MBA Entrance Preparation", "Quantitative aptitude, verbal ability, and data interpretation modules with mocks."),
            ("IELTS & TOEFL Preparation", "Band 7+ target coaching with speaking, writing, reading, and listening modules."),
            ("CA Foundation & Intermediate Tutoring", "Accounts, law, taxation, and cost accounting guided sessions with revision tests."),
            ("Stock Market & Trading Mentorship", "Technical analysis, chart reading, risk management, and live trade review sessions."),
            ("Data Science & ML Bootcamp", "Python, pandas, sklearn, and deep learning project-based intensive online bootcamp."),
            ("Digital Marketing Certification Course", "SEO, SEM, social media, email marketing, and Google Analytics certification prep."),
            ("Interview Preparation & Resume Coaching", "Mock HR and technical interviews, resume critiques, and salary negotiation tips."),
        ],
    },
    "Appliance Repair": {
        "price_type": "fixed", "price_range": (300, 3000),
        "min_dur": (1, 1), "max_dur": (4, 4), "remote": False,
        "services": [
            ("Washing Machine Repair", "Front-load and top-load washing machine motor, PCB, and drum bearing repair."),
            ("Refrigerator Gas Refill & Repair", "Compressor servicing, thermostat replacement, and R600a refrigerant top-up."),
            ("Microwave Oven Repair", "Magnetron replacement, door seal fix, and PCB fault diagnosis for all brands."),
            ("Air Conditioner Deep Service", "Indoor unit coil cleaning, drain pipe flushing, and outdoor unit fin straightening."),
            ("Geyser & Water Heater Repair", "Heating element, thermostat, and pressure valve replacement for all geyser brands."),
            ("Dishwasher Repair & Maintenance", "Spray arm, pump, and door latch repair with descaling for dishwasher units."),
            ("Television Screen & Board Repair", "LED backlight, main board, and T-con board replacement for flat-panel TVs."),
            ("Chimney Filter Cleaning & Motor Fix", "Baffle filter degreasing, carbon filter replacement, and suction motor servicing."),
        ],
    },
}

PROVIDERS = [
    "Swift Care", "Royal Hands", "Heritage Guild", "Elite Pulse",
    "Vanguard Force", "Reliable Assist", "QuickFix Plumbers", "Metro Works",
    "Golden Touch", "TrueMatch Specialists", "Bright Star", "Prime Craft",
    "Alpha Services", "Zenith Hub", "Nexus Experts", "ProActive Team",
    "Citywide Care", "Urban Hero", "Citywide Plumbing Solutions", "QuickFix Services",
    "Ace Tech", "Prestige Pro", "Swifty Fixers", "Greenleaf Services",
    "NovaStar Works", "TechEdge Experts", "Home Harmony", "CityElite Squad",
    "BluePrint Agency", "EcoGuard Services", "Speedy Help", "Vertex Solutions",
    "Pioneer Assist", "Silver Lining Co", "Daily Ease", "HubPro Connect",
    "TrueNorth Services", "Radiant Care", "SafeHands Team", "Urban Pulse",
]


UNAVAILABLE_CODES = {
    "SVC-003", "SVC-012", "SVC-020", "SVC-038",
    "SVC-049", "SVC-058", "SVC-075", "SVC-090",
    "SVC-110", "SVC-130",
}

EXPENSIVE_CODES = {
    "SVC-010": None,   # price override set in loop
    "SVC-028": 95000.0,
    "SVC-085": None,   # Interior Design – Villa, use price_lo * 3.5
    "SVC-120": 250000.0,  # Event Management – Destination Wedding
}

NARROW_CODES = {"SVC-015", "SVC-033", "SVC-065", "SVC-100"}


def generate_services() -> list[dict]:
    services = []
    code_counter = 1

    remote_categories = {"Home Tutoring", "Web Design", "Legal Consultation", "Tutoring & Coaching", "Interior Design"}
    for category_index, (cat, cfg) in enumerate(CATEGORIES.items()):
        base_entries = list(cfg["services"])
        variants = []
        for i in range(50 - len(base_entries)):
            base_name, base_description = base_entries[i % len(base_entries)]
            base_description = base_description or f"Careful, reliable {cat.lower()} service delivered by an experienced specialist."
            styles = (
                f"For common problems and routine needs, {base_description}",
                f"Urgent appointment option: {base_description}",
                f"Budget-conscious package: {base_description}",
                f"Specialist technical service: {base_description}",
                f"Flexible scheduled visit: {base_description}",
            )
            variant_name = f"{base_name} Plus" if i < 4 else f"{base_name} Enhanced Package {i - 2}"
            variants.append((variant_name, styles[i % len(styles)]))
        for index, (name, desc) in enumerate(base_entries + variants):
            code = f"SVC-{code_counter:03d}"
            code_counter += 1
            price_lo, price_hi = cfg["price_range"]
            min_lo, min_hi = cfg["min_dur"]
            max_lo, max_hi = cfg["max_dur"]
            min_dur = round(rng.uniform(min_lo, min_hi), 1)
            max_dur = max(min_dur, round(rng.uniform(max_lo, max_hi), 1))
            price = round(rng.uniform(price_lo, price_hi), 2)
            if category_index < 4 and index == 11:
                price = round(price_hi * 3.5, 2)  # very expensive edge case
            if 4 <= category_index < 8 and index == 11:
                min_dur = max_dur = round(rng.uniform(min_lo, min_hi + 1), 0)
            services.append({
                "code": code, "name": name, "category": cat, "description": desc,
                "provider_name": rng.choice(PROVIDERS), "city": CITIES[index % len(CITIES)],
                "remote_available": cat in remote_categories and rng.random() < 0.70,
                "item_type": "service", "stock": None, "price_type": cfg["price_type"],
                "price": price, "min_duration_hours": min_dur, "max_duration_hours": max_dur,
                "available": not (category_index < 10 and index == 10),
                "available_days": rng.choice(AVAILABLE_DAYS_OPTIONS), "rating": round(rng.uniform(3.2, 4.9), 1),
            })

    for row in services:
        row["specs"] = {}
    return services


PRODUCTS: dict[str, dict] = {
    "Laptops": {"range": (30000, 120000), "brands": ["Lenovo", "HP", "Dell", "ASUS", "Acer"], "names": ["IdeaPad Slim 5", "Pavilion Plus", "Inspiron 14", "Vivobook Pro", "Swift Go", "ThinkBook 16", "Spectre x360", "Latitude 3440", "ROG Zephyrus", "Aspire 7"]},
    "Smartphones": {"range": (8000, 90000), "brands": ["Samsung", "Apple", "OnePlus", "Xiaomi", "Nothing"], "names": ["Galaxy A55", "iPhone 15", "Nord CE 4", "Redmi Note 13", "Phone 2a", "Galaxy S24", "iPhone 14", "OnePlus 12R", "Poco X6", "Xperia 10"]},
    "Home Appliances": {"range": (5000, 60000), "brands": ["LG", "Samsung", "Whirlpool", "Bosch", "Philips"], "names": ["Front Load Washer", "Double Door Refrigerator", "Inverter Split AC", "Microwave Oven", "Dishwasher", "Air Purifier", "Top Load Washer", "Robot Vacuum", "Water Purifier", "Convection Oven"]},
    "Furniture": {"range": (3000, 50000), "brands": ["Urban Ladder", "IKEA", "Nilkamal", "Wakefit", "HomeTown"], "names": ["Sheesham Study Desk", "Ergonomic Office Chair", "Queen Bed Frame", "Three Seater Sofa", "Dining Table Set", "Bookshelf Cabinet", "Coffee Table", "Wardrobe", "Recliner Chair", "TV Unit"]},
    "Fitness Equipment": {"range": (1500, 40000), "brands": ["Cultsport", "Fitkit", "PowerMax", "Decathlon", "Kobo"], "names": ["Adjustable Dumbbell Set", "Foldable Treadmill", "Exercise Bike", "Yoga Mat Pro", "Kettlebell Set", "Resistance Bands", "Home Gym Bench", "Skipping Rope", "Foam Roller", "Elliptical Trainer"]},
    "Cameras": {"range": (20000, 150000), "brands": ["Canon", "Sony", "Nikon", "Fujifilm", "GoPro"], "names": ["EOS R50 Mirrorless", "Alpha a6400", "Z50 Camera Kit", "X-S20 Mirrorless", "Hero 12 Action Camera", "EOS 90D DSLR", "Alpha ZV-E10", "D7500 DSLR", "Instax Mini Evo", "RX100 Compact"]},
    "Books & Stationery": {"range": (100, 3000), "brands": ["Penguin", "Classmate", "Camlin", "Moleskine", "Oxford"], "names": ["Atomic Habits Paperback", "Premium Notebook Set", "Watercolour Paint Kit", "Dotted Journal", "Exam Preparation Guide", "Gel Pen Pack", "Hardcover Planner", "Sketchbook A4", "Business Strategy Book", "Desk Organizer"]},
    "Kitchenware": {"range": (300, 8000), "brands": ["Prestige", "Hawkins", "Pigeon", "Milton", "Wonderchef"], "names": ["Nonstick Cookware Set", "Pressure Cooker", "Stainless Steel Bottle", "Knife Block Set", "Mixer Grinder", "Cast Iron Pan", "Storage Container Set", "Induction Cooktop", "Dinnerware Set", "Electric Kettle"]},
}


def generate_products() -> list[dict]:
    products: list[dict] = []
    for category_index, (category, cfg) in enumerate(PRODUCTS.items()):
        for index in range(50):
            spec_index = index % len(cfg["names"])
            base_name = cfg["names"][spec_index]
            if index >= len(cfg["names"]):
                base_name = f"{base_name} Edition {index // len(cfg['names']) + 1}"
            n = category_index * 50 + index + 1
            specs = _product_specs(category, index, cfg["brands"][spec_index % len(cfg["brands"])])
            name = _product_name(category, base_name, specs)
            price = round(rng.uniform(*cfg["range"]), 2)
            if category == "Laptops":
                price = min(120000, 30000 + specs["ram_gb"] * 900 + specs["storage_gb"] * 18 + (18000 if specs["gpu"] == "dedicated" else 0))
            elif category == "Smartphones":
                price = min(90000, 8000 + specs["ram_gb"] * 900 + specs["storage_gb"] * 25 + (5000 if specs["five_g"] else 0))
            if n in (9, 286):  # two deliberately expensive products
                price = cfg["range"][1]
            stock = 0 if index in {4, 14, 24, 34, 44} else rng.randint(1, 50)
            description = _product_description(category, specs)
            # Two near-duplicate pairs.
            if n in (51, 52):
                name = "Galaxy A55 5G" if n == 51 else "Galaxy A55 5G Plus"
            if n in (201, 202):
                name = "Adjustable Dumbbell Set 20kg" if n == 201 else "Adjustable Dumbbell Set 24kg"
            products.append({
                "code": f"PRD-{n:03d}", "name": name, "category": category,
                "description": description, "provider_name": cfg["brands"][index % len(cfg["brands"])],
                "city": CITIES[index % len(CITIES)],
                "remote_available": index % 2 == 0, "item_type": "product", "stock": stock,
                "specs": specs,
                "price_type": "fixed", "price": price, "min_duration_hours": None,
                "max_duration_hours": None, "available": True, "available_days": "Mon-Sun",
                "rating": round(rng.uniform(3.2, 4.9), 1),
            })
    return products


def _product_specs(category: str, i: int, brand: str) -> dict:
    slot = i % 10
    if category == "Laptops":
        ram = [8, 16, 32, 16, 32, 8, 16, 32, 16, 32][slot]
        storage = [256, 512, 1024, 512, 1024, 256, 512, 1024, 512, 1024][slot]
        return {"brand":brand,"ram_gb":ram,"storage_gb":storage,"storage_type":"HDD" if slot in (8, 9) else "SSD","screen_inches":[13.3,14.0,15.0,15.6,16.0,17.3,14.0,15.6,16.0,15.0][slot],"processor":["Intel Core i3","Intel Core i5","Intel Core i7","Intel Core i5","AMD Ryzen 7","AMD Ryzen 5","Intel Core i5","Intel Core i7","Intel Core i5","Intel Core i7"][slot],"gpu":"dedicated" if slot in (2,4,7,9) else "integrated","battery_hours":[7,9,11,13,8,10,12,14,9,11][slot],"weight_kg":[1.3,1.5,1.8,2.2,1.4,1.7,1.9,1.2,1.6,2.0][slot],"os":"macOS" if slot in (4,9) else "Windows"}
    if category == "Smartphones": return {"brand":brand,"ram_gb":[6,8,12,8,16,6,8,12,8,12][slot],"storage_gb":[128,256,512,256,512,128,256,512,256,512][slot],"screen_inches":[6.1,6.4,6.7,6.5,6.8,6.2,6.6,6.7,6.4,6.8][slot],"battery_mah":[4500,5000,6000,5000,5500,4800,5000,6000,5200,5500][slot],"camera_mp":[12,50,108,50,64,12,50,200,50,64][slot],"os":"iOS" if slot in (0,5) else "Android","five_g":slot not in (0,5)}
    if category == "Cameras": return {"brand":brand,"type":"mirrorless" if slot in (0,1,2,3,4,6,8) else "DSLR","megapixels":[24,32,24,40,32,32,32,32,40,32][slot],"video":"4K" if slot in (0,1,2,3,4,6,8) else "1080p","lens_mount":["E-mount","RF mount","Z mount","X mount","E-mount"][slot%5]}
    if category == "Home Appliances":
        kind = "washing machine" if slot in (0,1,2,3,4,6,7,8) else "refrigerator"
        unit = "kg" if kind == "washing machine" else "litres"
        capacity = [6,7,8,7,9,280,300,350,300,250][slot] if kind == "washing machine" else [7,8,6,9,10,280,300,350,300,250][slot]
        stars = [4,5,5,4,5,4,5,4,5,5][slot]
        return {"brand":brand,"capacity":capacity,"capacity_unit":unit,"energy_rating_stars":stars,"type":kind,"power_watts":[900,1200,1400,1100,1600,1000,1300,1500,1200,1800][slot]}
    if category == "Furniture": return {"brand":brand,"material":"solid wood" if slot in (0,1,2,3,4) else "fabric","seats":[2,4,6,4,3,2,4,6,3,4][slot],"color":["black","brown","grey","natural","blue"][slot%5]}
    if category == "Fitness Equipment": return {"brand":brand,"type":"treadmill" if slot in (0,1,2,3,4) else "exercise bike","max_user_weight_kg":[100,120,150,120,180,100,120,150,130,180][slot],"foldable":slot in (0,1,2,3,4,6,8)}
    if category == "Kitchenware": return {"brand":brand,"material":"stainless steel" if slot in (0,1,2,3,4) else "cast iron","capacity_litres":[3,5,7,5,8,2,3,4,5,6][slot],"induction_compatible":slot not in (0,5)}
    return {"brand":brand,"format":"paperback" if slot in (0,1,2,3,4) else "hardcover","pages":[200,300,400,300,500,250,350,450,300,400][slot]}


def _product_name(category: str, name: str, specs: dict) -> str:
    brand = specs.get("brand", "")
    if category == "Laptops": return f"{brand} {name} {str(specs['processor']).replace('Intel Core ', '').replace('AMD ', '')} {specs['ram_gb']}GB"
    if category == "Smartphones": return f"{brand} {name} {specs['ram_gb']}GB {specs['storage_gb']}GB"
    if category == "Cameras": return f"{brand} {name} {specs['megapixels']}MP {specs['video']}"
    if category == "Home Appliances": return f"{brand} {name} {specs['capacity']}{specs['capacity_unit']} {specs['type']}"
    if category == "Furniture": return f"{brand} {name} {specs['material']} {specs['seats']} seat"
    if category == "Fitness Equipment": return f"{brand} {name} {specs['max_user_weight_kg']}kg"
    if category == "Kitchenware": return f"{brand} {name} {specs['capacity_litres']} litre"
    return f"{brand} {name} {specs['format']} {specs['pages']} pages"


def _product_description(category: str, specs: dict) -> str:
    return f"{category} by {specs.get('brand', 'trusted brand')} with specifications: " + ", ".join(f"{v} {k.replace('_', ' ')}" for k, v in specs.items()) + ". Made for reliable everyday performance and practical ownership."


def main() -> None:
    services = generate_services()
    assert len(services) == 1000, f"Expected 1000 services, got {len(services)}"

    products = generate_products()
    assert len(products) == 400, f"Expected 400 products, got {len(products)}"
    assert all(len(p["specs"]) >= 3 for p in products)
    required_service_fields = ("code", "name", "category", "description", "provider_name", "city", "price_type", "price", "min_duration_hours", "max_duration_hours")
    required_product_fields = ("code", "name", "category", "description", "provider_name", "price", "specs")
    assert all(all(row.get(field) not in (None, "") for field in required_service_fields) for row in services)
    assert all(len(row["description"].strip()) >= 30 for row in services)
    assert all(all(row.get(field) not in (None, "") for field in required_product_fields) for row in products)
    assert all(len(row["description"].strip()) >= 30 and all(value not in (None, "") for value in row["specs"].values()) for row in products)
    _assert_coverage(services, products)
    # Verify edge cases
    unavailable = [s for s in services if not s["available"]]
    print(f"Unavailable services: {len(unavailable)} (expected 10)")
    print(f"Listings with complete descriptions: {len(services) + len(products)} (all generated listings)")
    narrow = [s for s in services if s["min_duration_hours"] == s["max_duration_hours"]]
    print(f"Narrow duration range services: {len(narrow)}")

    # Write CSV
    fieldnames = list(services[0].keys())
    csv_path = DATA_DIR / "services.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows([{**row, "specs": json.dumps(row.get("specs", {}), ensure_ascii=False)} for row in services])
    print(f"Written: {csv_path} ({len(services)} service rows)")

    # Write JSON
    json_path = DATA_DIR / "services.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(services, f, indent=2, ensure_ascii=False)
    print(f"Written: {json_path}")

    # Export the same 400 seeded products to a product-only catalog. Service
    # rows and their file/schema are left unchanged; inventory/location fields
    # are intentionally absent from this product file.
    product_path = DATA_DIR / "products.json"
    category_aliases = {"Laptops": "laptop", "Smartphones": "mobile"}
    clean_products = []
    for row in products:
        specs = dict(row.get("specs") or {})
        brand = row.get("provider_name") or specs.get("brand", "")
        specs.pop("brand", None)
        clean_products.append({
            "code": row["code"], "name": row["name"], "brand": brand,
            "category": category_aliases.get(row["category"], row["category"]),
            "price": row["price"], "specs": specs, "description": row["description"],
        })
    with open(product_path, "w", encoding="utf-8") as f:
        json.dump(clean_products, f, indent=2, ensure_ascii=False)
    print(f"Written: {product_path} ({len(clean_products)} products; no service inventory fields)")

    product_csv = DATA_DIR / "products.csv"
    product_fields = list(clean_products[0].keys())
    with open(product_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=product_fields)
        writer.writeheader()
        writer.writerows([{**row, "specs": json.dumps(row["specs"], ensure_ascii=False)} for row in clean_products])
    print(f"Written: {product_csv} ({len(clean_products)} product rows)")

    # Maintain a product-only catalog without city, stock, availability, or
    # duration fields. The combined file remains for backwards compatibility.
    product_path = DATA_DIR / "products.json"
    clean_products = []
    category_aliases = {"Laptops": "laptop", "Smartphones": "mobile"}
    for row in products:
        specs = dict(row.get("specs") or {})
        brand = row.get("provider_name") or specs.get("brand", "")
        specs.pop("brand", None)
        clean_products.append({
            "code": row["code"], "name": row["name"], "brand": brand,
            "category": category_aliases.get(row["category"], row["category"]),
            "price": row["price"], "specs": specs, "description": row["description"],
        })
    with open(product_path, "w", encoding="utf-8") as f:
        json.dump(clean_products, f, indent=2, ensure_ascii=False)
    print(f"Written: {product_path} ({len(clean_products)} products; no service inventory fields)")

    # Write sample requests
    _write_sample_requests()
    # Write golden queries
    _write_golden_queries(services, clean_products)
    _write_no_result_queries()


def _assert_coverage(services: list[dict], products: list[dict]) -> None:
    assert all(sum(row["category"] == category for row in services) == 50 for category in CATEGORIES)
    assert all(sum(row["category"] == category for row in products) == 50 for category in PRODUCTS)
    print("\nCategory / city coverage (service, product):")
    for category in list(CATEGORIES) + list(PRODUCTS):
        cells = []
        for city in CITIES:
            service_count = sum(r["category"] == category and r["city"] == city for r in services)
            product_count = sum(r["category"] == category and r["city"] == city for r in products)
            total = service_count + product_count
            assert total >= 2, f"Coverage failure: {category} in {city} has {total} items"
            cells.append(f"{city}={service_count}/{product_count}")
        print(f"  {category}: " + ", ".join(cells))
    assert len(services) == 1000 and len(products) == 400


def _write_no_result_queries() -> None:
    queries = [
        {"service_needed": "Electrical repair", "city": "Surat", "duration_hours": 2, "budget": 5000, "item_type": "service", "relevant_categories": ["Electrical Repair"]},
        {"service_needed": "Laptop for coding", "city": "Kolkata", "budget": 60000, "item_type": "product", "relevant_categories": ["Laptops"]},
        {"service_needed": "Photography service", "city": "Chennai", "duration_hours": 4, "budget": 30000, "item_type": "service", "relevant_categories": ["Photography"]},
    ]
    path = DATA_DIR / "no_result_queries.json"
    path.write_text(json.dumps(queries, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Written: {path} ({len(queries)} deliberate zero-result queries)")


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
        {"service_needed": "Interior designer needed for modular kitchen in 3BHK", "city": "Mumbai", "duration_hours": 10.0, "budget": 80000.0, "customer_ref": "CUST-011"},
        {"service_needed": "Pest control for cockroaches and bed bugs in my apartment", "city": "Delhi", "duration_hours": 3.0, "budget": 4000.0, "customer_ref": "CUST-012"},
        {"service_needed": "Event planning for a 100 person wedding ceremony", "city": "Jaipur", "duration_hours": 12.0, "budget": 150000.0, "customer_ref": "CUST-013"},
        {"service_needed": "Bridal makeup and hairstyling for wedding day", "city": "Bengaluru", "duration_hours": 3.0, "budget": 5000.0, "customer_ref": "CUST-014"},
        {"service_needed": "iPhone screen replacement and battery swap", "city": "Pune", "duration_hours": 1.5, "budget": 3500.0, "customer_ref": "CUST-015"},
        {"service_needed": "Packers and movers for intercity home shifting to Bengaluru", "city": "Hyderabad", "duration_hours": 8.0, "budget": 30000.0, "customer_ref": "CUST-016"},
        {"service_needed": "Daily home cook needed for lunch and dinner for family of 4", "city": "Chennai", "duration_hours": 3.0, "budget": 8000.0, "customer_ref": "CUST-017"},
        {"service_needed": "Security guard for residential gated community night shift", "city": "Ahmedabad", "duration_hours": 12.0, "budget": 6000.0, "customer_ref": "CUST-018"},
        {"service_needed": "UPSC coaching and guidance for prelims preparation", "city": "Delhi", "duration_hours": 2.0, "budget": 15000.0, "customer_ref": "CUST-019"},
        {"service_needed": "Washing machine not draining water, need repair", "city": "Jaipur", "duration_hours": 2.0, "budget": 2000.0, "customer_ref": "CUST-020"},
        {"service_needed": "Looking for yoga trainer for morning sessions", "city": "Mumbai", "duration_hours": 1.0, "budget": 4000.0, "customer_ref": "CUST-021"},
        {"service_needed": "Need a chef for a dinner party of 20 guests with continental menu", "city": "Bengaluru", "duration_hours": 4.0, "budget": 10000.0, "customer_ref": "CUST-022"},
        {"service_needed": "Water tank cleaning for overhead tank in apartment", "city": "Hyderabad", "duration_hours": 2.0, "budget": 2500.0, "customer_ref": "CUST-023"},
        {"service_needed": "CCTV installation for home security with remote viewing", "city": "Delhi", "duration_hours": 4.0, "budget": 8000.0, "customer_ref": "CUST-024"},
        {"service_needed": "Full-stack website for my small e-commerce business", "city": "Pune", "duration_hours": 30.0, "budget": 40000.0, "customer_ref": "CUST-025"},
    ]
    product_requests = [
        ("laptop for work and coding", "Jaipur", 90000), ("5G smartphone with great camera", "Delhi", 60000),
        ("front load washing machine", "Mumbai", 45000), ("ergonomic office chair", "Bengaluru", 20000),
        ("treadmill for home workout", "Pune", 35000), ("mirrorless camera for travel", "Hyderabad", 120000),
        ("exam notebook and pens", "Chennai", 1500), ("pressure cooker and cookware", "Kolkata", 6000),
        ("compact laptop for students", "Ahmedabad", 70000), ("budget Android phone", "Surat", 25000),
    ]
    for i, (needed, city, budget) in enumerate(product_requests, 26):
        requests.append({"service_needed": needed, "city": city, "budget": budget, "item_type": "product", "customer_ref": f"CUST-{i:03d}"})
    sample_specs = [
        {"ram_gb":16,"storage_gb":512}, {"ram_gb":8,"five_g":True,"camera_mp":50},
        {"type":"washing machine","capacity":7}, {"material":"fabric"},
        {"type":"treadmill"}, {"type":"mirrorless","video":"4K"},
        {"format":"paperback"}, {"material":"stainless steel"},
        {"ram_gb":16}, {"five_g":True},
    ]
    for request, requested_specs in zip(requests[25:35], sample_specs):
        request["specs"] = requested_specs
    requests.extend([
        {"service_needed": "camera for a wedding shoot", "city": "Delhi", "duration_hours": 8, "budget": 100000, "item_type": "any"},
        {"service_needed": "fitness equipment and personal training", "city": "Mumbai", "duration_hours": 1, "budget": 30000, "item_type": "any"},
        {"service_needed": "kitchen setup and a chef", "city": "Bengaluru", "duration_hours": 3, "budget": 12000, "item_type": "any"},
        {"service_needed": "website laptop for my business", "city": "Pune", "duration_hours": 10, "budget": 90000, "item_type": "any"},
        {"service_needed": "buy a smartphone", "city": "Jaipur", "budget": 50000, "item_type": "product"},
        {"service_needed": "need home cleaning", "city": "Delhi", "budget": 4000, "item_type": "service"},
    ])
    for index, request in enumerate(requests):
        request["city"] = CITIES[index % len(CITIES)]
    path = DATA_DIR / "sample_requests.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(requests, f, indent=2, ensure_ascii=False)
    print(f"Written: {path} ({len(requests)} requests)")


def _write_golden_queries(services: list[dict], products: list[dict]) -> None:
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
        # New golden queries for new categories
        {"service_needed": "Modular kitchen interior design for my 2BHK apartment", "city": "Mumbai", "duration_hours": 10.0, "budget": 80000.0, "relevant_categories": ["Interior Design"]},
        {"service_needed": "Cockroach and termite pest control treatment for flat", "city": "Delhi", "duration_hours": 3.0, "budget": 5000.0, "relevant_categories": ["Pest Control"]},
        {"service_needed": "Wedding event planning and full coordination service", "city": "Jaipur", "duration_hours": 12.0, "budget": 200000.0, "relevant_categories": ["Event Management"]},
        {"service_needed": "Bridal makeup and hairstyling for wedding ceremony", "city": "Bengaluru", "duration_hours": 3.0, "budget": 6000.0, "relevant_categories": ["Salon & Beauty"]},
        {"service_needed": "iPhone cracked screen and battery replacement", "city": "Pune", "duration_hours": 2.0, "budget": 4000.0, "relevant_categories": ["Mobile & Gadget Repair"]},
        {"service_needed": "Home shifting packers and movers service within city", "city": "Hyderabad", "duration_hours": 6.0, "budget": 15000.0, "relevant_categories": ["Packers & Movers"]},
        {"service_needed": "Daily home cook for lunch and dinner for family", "city": "Chennai", "duration_hours": 3.0, "budget": 10000.0, "relevant_categories": ["Cooking & Chef Services"]},
        {"service_needed": "Security guard for residential society night shift", "city": "Ahmedabad", "duration_hours": 12.0, "budget": 7000.0, "relevant_categories": ["Security Services"]},
        {"service_needed": "UPSC and competitive exam coaching for civil services", "city": "Delhi", "duration_hours": 2.0, "budget": 20000.0, "relevant_categories": ["Tutoring & Coaching"]},
        {"service_needed": "Washing machine not working, need repair at home", "city": "Jaipur", "duration_hours": 2.0, "budget": 2000.0, "relevant_categories": ["Appliance Repair"]},
        {"service_needed": "Refrigerator gas refill and cooling problem fix", "city": "Mumbai", "duration_hours": 2.0, "budget": 3000.0, "relevant_categories": ["Appliance Repair"]},
        {"service_needed": "Product Launch Event Management", "city": "Bengaluru", "duration_hours": 8.0, "budget": 100000.0, "relevant_categories": ["Event Management"]},
        {"service_needed": "Mosquito fogging and pest control for garden area", "city": "Hyderabad", "duration_hours": 2.0, "budget": 3500.0, "relevant_categories": ["Pest Control"]},
        {"service_needed": "Hair colouring and keratin straightening treatment", "city": "Pune", "duration_hours": 2.0, "budget": 4000.0, "relevant_categories": ["Salon & Beauty"]},
        {"service_needed": "Laptop overheating and slow performance repair", "city": "Delhi", "duration_hours": 2.0, "budget": 3000.0, "relevant_categories": ["Mobile & Gadget Repair"]},
        {"service_needed": "Bike & Scooter Transport", "city": "Delhi", "duration_hours": 4.0, "budget": 8000.0, "relevant_categories": ["Packers & Movers"]},
        {"service_needed": "Stock market and trading mentorship course", "city": "Mumbai", "duration_hours": 2.0, "budget": 10000.0, "relevant_categories": ["Tutoring & Coaching"]},
        {"service_needed": "CCTV camera installation and home security wiring", "city": "Bengaluru", "duration_hours": 4.0, "budget": 8000.0, "relevant_categories": ["Electrical Repair"]},
        {"service_needed": "Continental chef for dinner party at home for 15 people", "city": "Mumbai", "duration_hours": 4.0, "budget": 12000.0, "relevant_categories": ["Cooking & Chef Services"]},
        {"service_needed": "Office security guard for corporate premises during night", "city": "Ahmedabad", "duration_hours": 12.0, "budget": 8000.0, "relevant_categories": ["Security Services"]},
    ]
    product_query_specs = []
    mixed_specs = [
        ("camera for a wedding shoot", ["Cameras", "Photography"]),
        ("fitness equipment and trainer", ["Fitness Equipment", "Fitness Training"]),
        ("kitchen cookware and chef", ["Kitchenware", "Cooking & Chef Services"]),
        ("laptop for website design", ["Laptops", "Web Design"]),
        ("home furniture and interior design", ["Furniture", "Interior Design"]),
        ("smartphone repair or replacement", ["Smartphones", "Mobile & Gadget Repair"]),
    ]
    for i, (needed, categories) in enumerate(mixed_specs):
        queries.append({"service_needed": needed, "city": CITIES[i % len(CITIES)], "duration_hours": 4.0, "budget": 200000, "item_type": "any", "relevant_categories": categories})
    spec_queries = [
        ("Laptops", "laptop with 16GB RAM and 512GB SSD, 15.6 inch, i5", {"ram_gb":16,"storage_gb":512,"screen_inches":15.6,"processor":"Intel Core i5"}),
        ("Laptops", "laptop with 32GB RAM and 1TB SSD", {"ram_gb":32,"storage_gb":1024}),
        ("Laptops", "light laptop i7 16GB RAM", {"processor":"Intel Core i7","ram_gb":16}),
        ("Smartphones", "phone with 8GB RAM, 5G and 50MP camera", {"ram_gb":8,"five_g":True,"camera_mp":50}),
        ("Smartphones", "smartphone 12GB RAM 256GB storage", {"ram_gb":12,"storage_gb":256}),
        ("Smartphones", "phone with 6000mAh battery", {"battery_mah":6000}),
        ("Cameras", "4K mirrorless camera", {"video":"4K","type":"mirrorless"}),
        ("Cameras", "DSLR camera 32 megapixels", {"type":"DSLR","megapixels":32}),
        ("Cameras", "mirrorless camera for 4K video", {"type":"mirrorless","video":"4K"}),
        ("Home Appliances", "washing machine 7 kg 5 star", {"capacity":7,"energy_rating_stars":5}),
        ("Home Appliances", "refrigerator 300 litre 4 star", {"capacity":300,"energy_rating_stars":4}),
        ("Home Appliances", "microwave 1200 watts", {"power_watts":1200}),
        ("Furniture", "solid wood table for four seats", {"material":"solid wood","seats":4}),
        ("Furniture", "fabric sofa with 3 seats", {"material":"fabric","seats":3}),
        ("Fitness Equipment", "foldable treadmill supports 120 kg", {"foldable":True,"max_user_weight_kg":120}),
        ("Fitness Equipment", "exercise bike for 150kg user", {"max_user_weight_kg":150}),
        ("Kitchenware", "stainless steel 5 litre cooker induction compatible", {"material":"stainless steel","capacity_litres":5,"induction_compatible":True}),
        ("Kitchenware", "cast iron pan 3 litres", {"material":"cast iron","capacity_litres":3}),
        ("Books & Stationery", "paperback book 300 pages", {"format":"paperback","pages":300}),
        ("Books & Stationery", "hardcover book with 400 pages", {"format":"hardcover","pages":400}),
    ]
    for i, (category, needed, expected_specs) in enumerate(spec_queries):
        queries.append({"service_needed":needed,"city":CITIES[i%len(CITIES)],"budget":250000,"item_type":"product","relevant_categories":[category],"expected_specs":expected_specs,"specs":expected_specs})
    product_categories = set(PRODUCTS)
    for index, query in enumerate(queries):
        query["city"] = CITIES[0]
        query["duration_hours"] = None
        query["budget"] = 250000.0
        cats = set(query["relevant_categories"])
        if cats <= product_categories:
            query["item_type"] = "product"
        elif cats & product_categories:
            query["item_type"] = "any"
        else:
            query["item_type"] = "service"
        if query.get("expected_specs"):
            category = query["relevant_categories"][0]
            product_category = {"Laptops": "laptop", "Smartphones": "mobile"}.get(category, category)
            relevant = [p for p in products if p["category"] == product_category and p["price"] <= query["budget"]
                        and all((float(p["specs"].get(k, -1)) >= float(v)) if isinstance(v, (int, float)) and not isinstance(v, bool)
                                else str(p["specs"].get(k, "")).lower() == str(v).lower()
                                for k, v in query["expected_specs"].items())]
            assert len(relevant) >= 10, f"Spec coverage <10: {query['service_needed']} ({len(relevant)})"
            print(f"  spec coverage: {query['service_needed']}: {len(relevant)} products meet all requested features (>=10 required)")
            query["relevant_categories"] = [product_category]
            query["expected_category"] = product_category
            query["specs"] = query["expected_specs"]
        elif query["item_type"] == "service":
            relevant = [row for row in services if row["category"] in cats and row["city"] == query["city"]
                        and row["available"] and row["price"] <= query["budget"]
                        and (query.get("duration_hours") is None or row["min_duration_hours"] <= query["duration_hours"] <= row["max_duration_hours"])]
            assert len(relevant) >= 1, f"Service golden query has no eligible item: {query['service_needed']}"
    # Each row declares its search scope for the unified evaluator.
    for query in queries:
        query.setdefault("item_type", "service")
    assert len([q for q in queries if q.get("expected_specs")]) >= 20
    path = DATA_DIR / "golden_queries.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(queries, f, indent=2, ensure_ascii=False)
    print(f"Written: {path} ({len(queries)} queries; {sum(bool(q.get('expected_specs')) for q in queries)} spec queries)")


if __name__ == "__main__":
    main()
