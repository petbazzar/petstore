import os
import json
from pathlib import Path
from datetime import date, timedelta
import bcrypt
import psycopg

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://pawbazaar:pawbazaar_dev_password@localhost:5432/pawbazaar",
)


def hash_pw(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def run_seed():
    schema_path = Path(__file__).parent / "schema.sql"
    schema_sql = schema_path.read_text(encoding="utf-8")

    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(schema_sql)
            conn.commit()

            # Check if already seeded
            cur.execute("SELECT COUNT(*) FROM users")
            if cur.fetchone()[0] > 0:
                print("Database already seeded. Skipping duplicate seed.")
                return

            pw_hash = hash_pw("password123")

            # 1. Users
            users_data = [
                ("customer@pawbazaar.in", pw_hash, "Santhosh Kumar", "+91 98421 55100", "customer", "Anna Nagar, Madurai", "625020", 9.9252, 78.1490),
                ("shop@pawbazaar.in", pw_hash, "Karthik Sundaram", "+91 98421 34811", "shop_owner", "Anna Nagar, Madurai", "625020", 9.9234, 78.1468),
                ("koodal@pawbazaar.in", pw_hash, "Priya Natarajan", "+91 93610 80788", "shop_owner", "KK Nagar, Madurai", "625020", 9.9329, 78.1430),
                ("vaigai@pawbazaar.in", pw_hash, "Ramesh Pandian", "+91 99405 16550", "shop_owner", "Bypass Road, Madurai", "625016", 9.9188, 78.0965),
                ("admin@pawbazaar.in", pw_hash, "Ananya Krishnan", "+91 94430 11223", "admin", "KK Nagar, Madurai", "625020", 9.9320, 78.1410),
            ]
            user_ids = {}
            for u in users_data:
                cur.execute(
                    """
                    INSERT INTO users (email, password_hash, full_name, phone, role, default_locality, default_pincode, default_lat, default_lng)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id
                    """,
                    u,
                )
                user_ids[u[0]] = cur.fetchone()[0]

            # 2. Pet Types
            pet_types_data = [
                ("Dogs", "dogs", "Complete nutrition, chews, walks & care for puppies to seniors", "/images/pet-dog.jpg", 1),
                ("Cats", "cats", "Ocean fish kibbles, gravy pouches, clumping litter & cozy beds", "/images/pet-cat.jpg", 2),
                ("Birds", "birds", "Natural seed mixes, mineral blocks & cage essentials", "/images/pet-bird.jpg", 3),
                ("Fish & Aquatics", "fish", "Floating pellets, color enhancers & crystal-clear tank care", "/images/pet-fish.jpg", 4),
                ("Small Pets", "small-pets", "Nutritious hay, pellets & gentle care for rabbits and hamsters", "/images/pet-small.jpg", 5),
            ]
            pet_ids = {}
            for pt in pet_types_data:
                cur.execute(
                    "INSERT INTO pet_types (name, slug, tagline, image_url, display_order) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                    pt,
                )
                pet_ids[pt[1]] = cur.fetchone()[0]

            # 3. Categories & Subcategories
            categories_data = [
                (pet_ids["dogs"], "Dog Food", "dog-food", "Dry kibble, wet gravy meals & puppy formulas", "/images/prod-dog-dry-food.jpg", 1),
                (pet_ids["dogs"], "Dog Treats & Chews", "dog-treats", "Dental sticks, chicken jerky & training rewards", "/images/prod-dog-treats.jpg", 2),
                (pet_ids["dogs"], "Walk & Travel Gear", "walk-gear", "Padded harnesses, leashes & collars", "/images/prod-harness-leash.jpg", 3),
                (pet_ids["cats"], "Cat Food", "cat-food", "Dry kibbles & gourmet tuna/chicken gravy pouches", "/images/prod-cat-dry-food.jpg", 4),
                (pet_ids["cats"], "Cat Litter & Hygiene", "cat-litter", "Odor-control clumping bentonite & tofu litter", "/images/prod-cat-litter.jpg", 5),
                (pet_ids["dogs"], "Grooming & Bath", "grooming-bath", "Botanical shampoos, tick control & coat care", "/images/prod-grooming-shampoo.jpg", 6),
                (pet_ids["dogs"], "Beds & Toys", "beds-toys", "Orthopedic bolster beds, rope toys & chew balls", "/images/prod-toys-bed.jpg", 7),
                (pet_ids["dogs"], "Health & Supplements", "health-supplements", "Omega-3 salmon oil, multivitamins & joint support", "/images/prod-supplements.jpg", 8),
                (pet_ids["birds"], "Bird Food & Care", "bird-food", "Seed blends for budgies, cockatiels & lovebirds", "/images/prod-bird-fish-food.jpg", 9),
                (pet_ids["fish"], "Fish & Aquarium Food", "fish-food", "Floating pellets & immunity-boosting flakes", "/images/prod-bird-fish-food.jpg", 10),
            ]
            cat_ids = {}
            for c in categories_data:
                cur.execute(
                    "INSERT INTO categories (pet_type_id, name, slug, description, image_url, display_order) VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                    c,
                )
                cat_ids[c[2]] = cur.fetchone()[0]

            subcategories_data = [
                (cat_ids["dog-food"], "Dry Dog Food", "dry-dog-food"),
                (cat_ids["dog-food"], "Puppy Food", "puppy-food"),
                (cat_ids["dog-food"], "Wet Dog Food", "wet-dog-food"),
                (cat_ids["cat-food"], "Dry Cat Food", "dry-cat-food"),
                (cat_ids["cat-food"], "Wet Cat Food", "wet-cat-food"),
                (cat_ids["dog-treats"], "Dental Chews", "dental-chews"),
                (cat_ids["dog-treats"], "Natural Jerky", "natural-jerky"),
                (cat_ids["grooming-bath"], "Shampoos & Conditioners", "shampoos"),
                (cat_ids["walk-gear"], "Harnesses & Leashes", "harnesses-leashes"),
                (cat_ids["cat-litter"], "Clumping Litter", "clumping-litter"),
            ]
            subcat_ids = {}
            for sc in subcategories_data:
                cur.execute(
                    "INSERT INTO subcategories (category_id, name, slug) VALUES (%s, %s, %s) RETURNING id",
                    sc,
                )
                subcat_ids[sc[2]] = cur.fetchone()[0]

            # Category Attributes
            cat_attrs = [
                (cat_ids["dog-food"], "Life Stage", "select", ["Puppy", "Adult", "Senior"]),
                (cat_ids["dog-food"], "Breed Size", "select", ["Small Breed", "Medium Breed", "Large Breed", "All Breeds"]),
                (cat_ids["dog-food"], "Diet Type", "select", ["Standard", "Grain-Free", "High Protein", "Vet Diet"]),
                (cat_ids["cat-food"], "Life Stage", "select", ["Kitten", "Adult", "Senior"]),
                (cat_ids["cat-food"], "Flavor", "select", ["Ocean Fish", "Tuna", "Chicken", "Salmon"]),
            ]
            for ca in cat_attrs:
                cur.execute(
                    "INSERT INTO category_attributes (category_id, attribute_name, attribute_type, options_json) VALUES (%s, %s, %s, %s)",
                    (ca[0], ca[1], ca[2], json.dumps(ca[3])),
                )

            # 4. Brands
            brands_list = [
                ("Royal Canin", "royal-canin", "France", True),
                ("Pedigree", "pedigree", "India / USA", True),
                ("Drools", "drools", "India", True),
                ("Farmina N&D", "farmina-nd", "Italy", True),
                ("Whiskas", "whiskas", "Thailand / India", True),
                ("Me-O", "me-o", "Thailand", True),
                ("Sheba", "sheba", "Thailand", True),
                ("Himalaya", "himalaya", "India", True),
                ("Trixie", "trixie", "Germany", True),
                ("Purepet", "purepet", "India", False),
                ("SmartHeart", "smartheart", "Thailand", False),
                ("Boltz", "boltz", "India", False),
                ("Taiyo", "taiyo", "India", False),
                ("VetWell", "vetwell", "India", True),
            ]
            brand_ids = {}
            for b in brands_list:
                cur.execute(
                    "INSERT INTO brands (name, slug, country, is_featured) VALUES (%s, %s, %s, %s) RETURNING id",
                    b,
                )
                brand_ids[b[1]] = cur.fetchone()[0]

            # 5. Master Products & Variants (authentic Indian pet market products & INR prices)
            products_spec = [
                {
                    "name": "Royal Canin Maxi Adult Dry Dog Food",
                    "slug": "royal-canin-maxi-adult-dry-dog-food",
                    "brand": "royal-canin",
                    "pet": "dogs",
                    "cat": "dog-food",
                    "subcat": "dry-dog-food",
                    "image": "/images/prod-dog-dry-food.jpg",
                    "featured": True,
                    "tags": ["Best Seller", "Large Breed", "Vet Recommended"],
                    "desc": "Tailored complete dry nutrition for large breed adult dogs (26 to 44 kg) aged 15 months to 5 years. Supports bone and joint health with EPA/DHA and high digestibility.",
                    "specs": {"Life Stage": "Adult (15m - 5y)", "Breed Size": "Large Breed (26-44 kg)", "Protein": "26%", "Shelf Life": "18 Months"},
                    "variants": [
                        ("RC-MAXI-1KG", "1 kg Pack", 1000, 860),
                        ("RC-MAXI-3KG", "3 kg Pack", 3000, 2350),
                        ("RC-MAXI-10KG", "10 kg Pack", 10000, 6950),
                    ],
                },
                {
                    "name": "Royal Canin Mini Puppy Dry Dog Food",
                    "slug": "royal-canin-mini-puppy-dry-dog-food",
                    "brand": "royal-canin",
                    "pet": "dogs",
                    "cat": "dog-food",
                    "subcat": "puppy-food",
                    "image": "/images/prod-puppy-food.jpg",
                    "featured": True,
                    "tags": ["Puppy Essential", "Immunity Boost"],
                    "desc": "Scientifically formulated dry kibble for small breed puppies (2 to 10 months) with antioxidants, vitamin E, and prebiotics to build strong natural defenses.",
                    "specs": {"Life Stage": "Puppy (2-10m)", "Breed Size": "Small Breed (up to 10 kg)", "Protein": "31%", "Kibble Size": "Mini"},
                    "variants": [
                        ("RC-MPUP-800G", "800 g Pack", 800, 820),
                        ("RC-MPUP-2KG", "2 kg Pack", 2000, 1980),
                        ("RC-MPUP-4KG", "4 kg Pack", 4000, 3690),
                    ],
                },
                {
                    "name": "Farmina N&D Ancestral Grain Chicken & Pomegranate Adult",
                    "slug": "farmina-nd-ancestral-grain-chicken-pomegranate",
                    "brand": "farmina-nd",
                    "pet": "dogs",
                    "cat": "dog-food",
                    "subcat": "dry-dog-food",
                    "image": "/images/prod-dog-dry-food.jpg",
                    "featured": True,
                    "tags": ["Low Glycemic", "Italian Formula", "High Protein"],
                    "desc": "Low ancestral grain recipe made with free-range Italian chicken, spelt, oats, and antioxidant-rich pomegranate for sustained energy and shiny coat.",
                    "specs": {"Life Stage": "Adult", "Breed Size": "Medium & Maxi", "Protein": "30%", "Origin": "Italy"},
                    "variants": [
                        ("FN-AGCP-2.5KG", "2.5 kg Pack", 2500, 2850),
                        ("FN-AGCP-12KG", "12 kg Pack", 12000, 10800),
                    ],
                },
                {
                    "name": "Drools Focus Puppy Super Premium Dry Dog Food",
                    "slug": "drools-focus-puppy-super-premium",
                    "brand": "drools",
                    "pet": "dogs",
                    "cat": "dog-food",
                    "subcat": "puppy-food",
                    "image": "/images/prod-puppy-food.jpg",
                    "featured": True,
                    "tags": ["Real Chicken #1", "DHA for Brain"],
                    "desc": "Super premium puppy nutrition with real chicken as the #1 ingredient, DHA for brain and eye development, and zero artificial fillers.",
                    "specs": {"Life Stage": "Puppy", "Breed Size": "All Breeds", "Flavor": "Real Chicken", "Shelf Life": "18 Months"},
                    "variants": [
                        ("DR-FOCP-1.2KG", "1.2 kg Pack", 1200, 560),
                        ("DR-FOCP-4KG", "4 kg Pack", 4000, 1690),
                        ("DR-FOCP-12KG", "12 kg Pack", 12000, 4490),
                    ],
                },
                {
                    "name": "Pedigree Chicken & Vegetables Adult Dry Dog Food",
                    "slug": "pedigree-chicken-vegetables-adult-dog-food",
                    "brand": "pedigree",
                    "pet": "dogs",
                    "cat": "dog-food",
                    "subcat": "dry-dog-food",
                    "image": "/images/prod-dog-dry-food.jpg",
                    "featured": False,
                    "tags": ["Everyday Value", "5 Signs of Health"],
                    "desc": "Complete and balanced daily meal enriched with zinc, omega 6 fatty acids, and quality protein for strong muscles and healthy digestion.",
                    "specs": {"Life Stage": "Adult (1+ yr)", "Breed Size": "All Breeds", "Flavor": "Chicken & Vegetables"},
                    "variants": [
                        ("PD-ADCV-1.2KG", "1.2 kg Pack", 1200, 310),
                        ("PD-ADCV-3KG", "3 kg Pack", 3000, 740),
                        ("PD-ADCV-10KG", "10 kg Pack", 10000, 2290),
                    ],
                },
                {
                    "name": "Pedigree Chicken & Milk Puppy Dry Dog Food",
                    "slug": "pedigree-chicken-milk-puppy-dog-food",
                    "brand": "pedigree",
                    "pet": "dogs",
                    "cat": "dog-food",
                    "subcat": "puppy-food",
                    "image": "/images/prod-puppy-food.jpg",
                    "featured": False,
                    "tags": ["Value Pack", "Calcium Rich"],
                    "desc": "Wholesome chicken and milk kibble tailored for growing puppies with optimal calcium-to-phosphorus ratio for strong teeth and bones.",
                    "specs": {"Life Stage": "Puppy (3-18m)", "Flavor": "Chicken & Milk", "Breed Size": "All Breeds"},
                    "variants": [
                        ("PD-PUPM-1.2KG", "1.2 kg Pack", 1200, 340),
                        ("PD-PUPM-3KG", "3 kg Pack", 3000, 810),
                    ],
                },
                {
                    "name": "Pedigree Adult Chicken & Liver Chunks in Gravy (Pack of 15)",
                    "slug": "pedigree-chicken-liver-gravy-wet-dog-food",
                    "brand": "pedigree",
                    "pet": "dogs",
                    "cat": "dog-food",
                    "subcat": "wet-dog-food",
                    "image": "/images/prod-dog-wet-food.jpg",
                    "featured": True,
                    "tags": ["Hydrating Meal", "Fussy Eaters"],
                    "desc": "Succulent tender chicken and liver chunks slow-cooked in savory gravy. Ideal as a topper over dry kibble or a complete moist meal.",
                    "specs": {"Life Stage": "Adult", "Format": "70g Pouches", "Moisture": "82%"},
                    "variants": [
                        ("PD-GRV-5PK", "Pack of 5 (5 x 70g)", 350, 250),
                        ("PD-GRV-15PK", "Pack of 15 (15 x 70g)", 1050, 720),
                    ],
                },
                {
                    "name": "Whiskas Adult (+1 Year) Ocean Fish Dry Cat Food",
                    "slug": "whiskas-adult-ocean-fish-dry-cat-food",
                    "brand": "whiskas",
                    "pet": "cats",
                    "cat": "cat-food",
                    "subcat": "dry-cat-food",
                    "image": "/images/prod-cat-dry-food.jpg",
                    "featured": True,
                    "tags": ["Cat Favorite", "Taurine Enriched"],
                    "desc": "Crunchy ocean fish pockets with a creamy center, balanced with omega 3 & 6, zinc, and taurine for sharp eyesight and glossy coat.",
                    "specs": {"Life Stage": "Adult (1+ yr)", "Flavor": "Ocean Fish", "Key Nutrient": "Taurine & Vitamin A"},
                    "variants": [
                        ("WH-OCN-480G", "480 g Pack", 480, 225),
                        ("WH-OCN-1.2KG", "1.2 kg Pack", 1200, 475),
                        ("WH-OCN-3KG", "3 kg Pack", 3000, 1090),
                    ],
                },
                {
                    "name": "Farmina N&D Grain-Free Ocean Herring & Orange Cat Food",
                    "slug": "farmina-nd-grain-free-ocean-herring-cat",
                    "brand": "farmina-nd",
                    "pet": "cats",
                    "cat": "cat-food",
                    "subcat": "dry-cat-food",
                    "image": "/images/prod-cat-dry-food.jpg",
                    "featured": True,
                    "tags": ["Grain-Free", "96% Animal Protein"],
                    "desc": "Ultra-premium grain-free feline diet crafted with wild-caught North Sea herring and Sicilian orange for sensitive stomachs and radiant fur.",
                    "specs": {"Life Stage": "Adult Cat", "Diet": "Grain-Free", "Protein": "44%", "Origin": "Italy"},
                    "variants": [
                        ("FN-CAT-300G", "300 g Pack", 300, 480),
                        ("FN-CAT-1.5KG", "1.5 kg Pack", 1500, 2150),
                    ],
                },
                {
                    "name": "Sheba Rich Premium Tuna Fillet in Jelly Wet Cat Food",
                    "slug": "sheba-tuna-fillet-in-jelly-wet-cat-food",
                    "brand": "sheba",
                    "pet": "cats",
                    "cat": "cat-food",
                    "subcat": "wet-cat-food",
                    "image": "/images/prod-cat-wet-food.jpg",
                    "featured": True,
                    "tags": ["Gourmet", "Real Tuna Fillets"],
                    "desc": "Delicate hand-flaked real tuna fillets suspended in silky savory jelly. Crafted for discerning adult cats who love rich seafood textures.",
                    "specs": {"Life Stage": "Adult Cat", "Format": "70g Pouches", "Flavor": "Tuna Fillet in Jelly"},
                    "variants": [
                        ("SH-TUN-6PK", "Pack of 6 (6 x 70g)", 420, 420),
                        ("SH-TUN-12PK", "Pack of 12 (12 x 70g)", 840, 799),
                    ],
                },
                {
                    "name": "Me-O Natural Clumping Bentonite Cat Litter — Lavender",
                    "slug": "me-o-clumping-bentonite-cat-litter",
                    "brand": "me-o",
                    "pet": "cats",
                    "cat": "cat-litter",
                    "subcat": "clumping-litter",
                    "image": "/images/prod-cat-litter.jpg",
                    "featured": True,
                    "tags": ["99% Dust Free", "Instant Clump"],
                    "desc": "Super-absorbent 100% natural bentonite clay litter that locks away odor instantly and forms tight, easy-to-scoop clumps.",
                    "specs": {"Material": "Natural Bentonite Clay", "Scent": "Mild Lavender", "Dust Level": "Ultra Low"},
                    "variants": [
                        ("MO-LIT-5L", "5 Litre Bag", 4200, 420),
                        ("MO-LIT-10L", "10 Litre Bag", 8400, 790),
                    ],
                },
                {
                    "name": "Drools Natural Chicken Jerky & Dental Chew Sticks",
                    "slug": "drools-natural-chicken-jerky-dental-chews",
                    "brand": "drools",
                    "pet": "dogs",
                    "cat": "dog-treats",
                    "subcat": "natural-jerky",
                    "image": "/images/prod-dog-treats.jpg",
                    "featured": False,
                    "tags": ["100% Real Chicken", "Tartar Control"],
                    "desc": "High-protein slow-roasted chicken jerky strips paired with chlorophyll dental chews that reduce plaque buildup by up to 80%.",
                    "specs": {"Life Stage": "All Ages (4m+)", "Main Ingredient": "Real Chicken Breast", "Preservatives": "None"},
                    "variants": [
                        ("DR-TR-150G", "150 g Pouch", 150, 240),
                        ("DR-TR-400G", "400 g Combo Pack", 400, 560),
                    ],
                },
                {
                    "name": "Himalaya Erina-EP Botanical Tick & Flea Shampoo",
                    "slug": "himalaya-erina-ep-tick-flea-shampoo",
                    "brand": "himalaya",
                    "pet": "dogs",
                    "cat": "grooming-bath",
                    "subcat": "shampoos",
                    "image": "/images/prod-grooming-shampoo.jpg",
                    "featured": True,
                    "tags": ["Vet Approved", "Plant Based", "pH Balanced"],
                    "desc": "Gentle botanical cleansing shampoo with neem, eucalyptus, and sweet flag to repel ticks and fleas while soothing itchy skin.",
                    "specs": {"Suitable For": "Dogs & Cats", "Key Herbs": "Neem & Eucalyptus", "Paraben Free": "Yes"},
                    "variants": [
                        ("HM-EP-200ML", "200 ml Bottle", 200, 285),
                        ("HM-EP-450ML", "450 ml Pump Bottle", 450, 540),
                    ],
                },
                {
                    "name": "Trixie Comfort Forest Padded Dog Harness & Rope Leash Set",
                    "slug": "trixie-comfort-padded-dog-harness-leash",
                    "brand": "trixie",
                    "pet": "dogs",
                    "cat": "walk-gear",
                    "subcat": "harnesses-leashes",
                    "image": "/images/prod-harness-leash.jpg",
                    "featured": True,
                    "tags": ["No-Pull Design", "Brass Hardware"],
                    "desc": "Breathable mesh-padded no-pull harness with solid brass D-rings and matching 1.5m braided nylon leash for effortless daily walks.",
                    "specs": {"Material": "Heavy-Duty Nylon & Breathable Mesh", "Hardware": "Anti-Rust Brass", "Color": "Forest Green"},
                    "variants": [
                        ("TX-HRN-SM", "Small (Chest 40-55 cm)", 280, 990),
                        ("TX-HRN-MD", "Medium (Chest 55-72 cm)", 340, 1190),
                        ("TX-HRN-LG", "Large (Chest 72-95 cm)", 410, 1390),
                    ],
                },
                {
                    "name": "Trixie Orthopedic Sage Bolster Pet Bed & Cotton Rope Toy",
                    "slug": "trixie-orthopedic-sage-bolster-pet-bed",
                    "brand": "trixie",
                    "pet": "dogs",
                    "cat": "beds-toys",
                    "subcat": "harnesses-leashes",
                    "image": "/images/prod-toys-bed.jpg",
                    "featured": False,
                    "tags": ["Washable Cover", "Joint Support"],
                    "desc": "Plush Sherpa-lined orthopedic bolster bed with removable machine-washable sage suede cover and anti-skid base.",
                    "specs": {"Suitable For": "Dogs & Cats", "Filling": "High-Density Orthopedic Foam", "Washable": "Yes"},
                    "variants": [
                        ("TX-BED-MD", "Medium (70 x 55 cm)", 1800, 1890),
                        ("TX-BED-LG", "Large (95 x 75 cm)", 2600, 2650),
                    ],
                },
                {
                    "name": "VetWell Wild Omega-3 Salmon Oil & Multivitamin Chews",
                    "slug": "vetwell-omega3-salmon-oil-multivitamin",
                    "brand": "vetwell",
                    "pet": "dogs",
                    "cat": "health-supplements",
                    "subcat": "shampoos",
                    "image": "/images/prod-supplements.jpg",
                    "featured": False,
                    "tags": ["Coat Shine", "Immunity", "Dogs & Cats"],
                    "desc": "Cold-pressed Norwegian salmon oil rich in EPA & DHA to stop excessive shedding, soothe dry skin, and support heart & joint mobility.",
                    "specs": {"Suitable For": "Dogs & Cats", "Dosage": "1 pump per 5 kg", "Purity": "100% Wild-Caught"},
                    "variants": [
                        ("VW-OMG-250ML", "250 ml Pump Bottle", 250, 690),
                        ("VW-OMG-COMBO", "250 ml Oil + 90 Chews Combo", 600, 1290),
                    ],
                },
                {
                    "name": "Boltz Natural Budgie & Cockatiel Daily Seed Mix",
                    "slug": "boltz-budgie-cockatiel-seed-mix",
                    "brand": "boltz",
                    "pet": "birds",
                    "cat": "bird-food",
                    "subcat": "dry-dog-food",
                    "image": "/images/prod-bird-fish-food.jpg",
                    "featured": False,
                    "tags": ["Triple Cleaned", "Zero Dust"],
                    "desc": "Nutrient-dense blend of yellow millet, canary seeds, striped sunflower, and vitamins for vibrant plumage and active singing birds.",
                    "specs": {"Suitable For": "Budgies, Cockatiels, Lovebirds", "Shelf Life": "12 Months"},
                    "variants": [
                        ("BZ-BRD-500G", "500 g Jar", 500, 240),
                        ("BZ-BRD-1.2KG", "1.2 kg Refill Pack", 1200, 460),
                    ],
                },
                {
                    "name": "Taiyo Special Floating Aquarium Fish Food Pellets",
                    "slug": "taiyo-special-floating-fish-pellets",
                    "brand": "taiyo",
                    "pet": "fish",
                    "cat": "fish-food",
                    "subcat": "dry-dog-food",
                    "image": "/images/prod-bird-fish-food.jpg",
                    "featured": False,
                    "tags": ["Non-Clouding", "Color Enhancer"],
                    "desc": "Spirulina-fortified floating micro pellets that enhance natural color in goldfish, betta, and tropical community fish without clouding tank water.",
                    "specs": {"Suitable For": "Goldfish, Tropical & Betta", "Pellet Type": "Floating Mini"},
                    "variants": [
                        ("TY-FSH-100G", "100 g Canister", 100, 145),
                        ("TY-FSH-500G", "500 g Value Pack", 500, 440),
                    ],
                },
            ]

            variant_ids = {}
            product_ids = {}
            for p in products_spec:
                cur.execute(
                    """
                    INSERT INTO master_products
                        (name, slug, brand_id, pet_type_id, category_id, subcategory_id, description, specifications_json, image_url, tags, is_featured)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (
                        p["name"],
                        p["slug"],
                        brand_ids[p["brand"]],
                        pet_ids[p["pet"]],
                        cat_ids[p["cat"]],
                        subcat_ids[p["subcat"]],
                        p["desc"],
                        json.dumps(p["specs"]),
                        p["image"],
                        p["tags"],
                        p["featured"],
                    ),
                )
                pid = cur.fetchone()[0]
                product_ids[p["slug"]] = pid
                cur.execute(
                    "INSERT INTO product_images (master_product_id, image_url, alt_text, is_primary, sort_order) VALUES (%s, %s, %s, TRUE, 1)",
                    (pid, p["image"], p["name"]),
                )
                for sku, label, weight_g, mrp in p["variants"]:
                    cur.execute(
                        """
                        INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr, attributes_json)
                        VALUES (%s, %s, %s, %s, %s, %s) RETURNING id
                        """,
                        (pid, sku, label, weight_g, mrp, json.dumps({"pack_size": label})),
                    )
                    variant_ids[sku] = cur.fetchone()[0]

            # 6. Shops in Madurai with real coordinates & distance-based delivery slabs
            shops_spec = [
                {
                    "owner": "shop@pawbazaar.in",
                    "name": "Meenakshi Pet Mart",
                    "slug": "meenakshi-pet-mart",
                    "desc": "Anna Nagar's trusted neighborhood pet supermarket stocking 100% genuine sealed nutrition packs, harnesses, and grooming essentials.",
                    "address": "Plot 42, 80 Feet Road, Near Suguna Stores, Anna Nagar",
                    "locality": "Anna Nagar",
                    "pincode": "625020",
                    "lat": 9.9234,
                    "lng": 78.1468,
                    "phone": "+91 98421 34811",
                    "email": "shop@pawbazaar.in",
                    "image": "/images/shop-interior.jpg",
                    "rating": 4.8,
                    "reviews": 284,
                    "max_km": 12.0,
                    "free_above": 1499.0,
                    "slabs": [
                        (0.0, 3.0, 0.0, "1–2 hrs Express"),
                        (3.0, 7.0, 35.0, "2–4 hrs Same Day"),
                        (7.0, 12.0, 65.0, "Same Day Evening"),
                    ],
                },
                {
                    "owner": "koodal@pawbazaar.in",
                    "name": "Koodal Paws & Care",
                    "slug": "koodal-paws-and-care",
                    "desc": "Vet-curated pet boutique in KK Nagar specializing in premium grain-free diets, feline nutrition, and natural supplements.",
                    "address": "No. 18, 4th Cross Street, Opposite Wakf Board College, KK Nagar",
                    "locality": "KK Nagar",
                    "pincode": "625020",
                    "lat": 9.9329,
                    "lng": 78.1430,
                    "phone": "+91 93610 80788",
                    "email": "koodal@pawbazaar.in",
                    "image": "/images/shop-interior.jpg",
                    "rating": 4.7,
                    "reviews": 196,
                    "max_km": 10.0,
                    "free_above": 1799.0,
                    "slabs": [
                        (0.0, 3.0, 20.0, "2 hrs Express"),
                        (3.0, 6.0, 45.0, "3–4 hrs Today"),
                        (6.0, 10.0, 75.0, "Next Morning"),
                    ],
                },
                {
                    "owner": "vaigai@pawbazaar.in",
                    "name": "Vaigai Pet Emporium",
                    "slug": "vaigai-pet-emporium",
                    "desc": "Large-format pet supply store on Bypass Road offering bulk dog food sacks, aquarium supplies, and bird nutrition at competitive prices.",
                    "address": "No. 112, Bypass Road, Near Kalavasal Signal",
                    "locality": "Bypass Road",
                    "pincode": "625016",
                    "lat": 9.9188,
                    "lng": 78.0965,
                    "phone": "+91 99405 16550",
                    "email": "vaigai@pawbazaar.in",
                    "image": "/images/shop-interior.jpg",
                    "rating": 4.6,
                    "reviews": 152,
                    "max_km": 14.0,
                    "free_above": 1999.0,
                    "slabs": [
                        (0.0, 4.0, 25.0, "2–3 hrs"),
                        (4.0, 9.0, 50.0, "Same Day"),
                        (9.0, 14.0, 80.0, "Within 24 hrs"),
                    ],
                },
                {
                    "owner": "vaigai@pawbazaar.in",
                    "name": "Thirumangalam Pet World",
                    "slug": "thirumangalam-pet-world",
                    "desc": "Serving Thirumangalam and Madurai South pet families with wholesale kibble pricing and local doorstep COD.",
                    "address": "Main Bazaar Road, Near Bus Stand, Thirumangalam",
                    "locality": "Thirumangalam",
                    "pincode": "625706",
                    "lat": 9.8235,
                    "lng": 77.9868,
                    "phone": "+91 94421 77890",
                    "email": "thirumangalam@pawbazaar.in",
                    "image": "/images/shop-interior.jpg",
                    "rating": 4.5,
                    "reviews": 78,
                    "max_km": 8.0,
                    "free_above": 1200.0,
                    "slabs": [
                        (0.0, 4.0, 0.0, "1–2 hrs"),
                        (4.0, 8.0, 40.0, "Same Day"),
                    ],
                },
            ]

            shop_ids = {}
            for s in shops_spec:
                cur.execute(
                    """
                    INSERT INTO shops (owner_user_id, name, slug, description, address, locality, city, pincode, latitude, longitude, phone, email, image_url, rating, review_count, max_delivery_km, free_delivery_above_inr, status)
                    VALUES (%s, %s, %s, %s, %s, %s, 'Madurai', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'approved')
                    RETURNING id
                    """,
                    (
                        user_ids[s["owner"]],
                        s["name"],
                        s["slug"],
                        s["desc"],
                        s["address"],
                        s["locality"],
                        s["pincode"],
                        s["lat"],
                        s["lng"],
                        s["phone"],
                        s["email"],
                        s["image"],
                        s["rating"],
                        s["reviews"],
                        s["max_km"],
                        s["free_above"],
                    ),
                )
                sid = cur.fetchone()[0]
                shop_ids[s["slug"]] = sid
                for min_k, max_k, chg, eta in s["slabs"]:
                    cur.execute(
                        "INSERT INTO shop_delivery_slabs (shop_id, min_km, max_km, charge_inr, estimated_time_label) VALUES (%s, %s, %s, %s, %s)",
                        (sid, min_k, max_k, chg, eta),
                    )

            # 7. Shop Listings (Multi-shop offers for every product with realistic price & stock variation)
            cur.execute("SELECT id, sku, mrp_inr FROM product_variants")
            all_variants = cur.fetchall()
            listing_map = {}

            shop_pricing = [
                ("meenakshi-pet-mart", 0.93, 14),
                ("koodal-paws-and-care", 0.96, 8),
                ("vaigai-pet-emporium", 0.94, 18),
                ("thirumangalam-pet-world", 0.91, 10),
            ]
            for idx, (vid, sku, mrp) in enumerate(all_variants):
                mrp_f = float(mrp)
                for s_idx, (s_slug, disc, base_stock) in enumerate(shop_pricing):
                    # Give most variants 3-4 shop offers; vary stock so some are low stock
                    if s_slug == "thirumangalam-pet-world" and idx % 2 == 1:
                        continue
                    price = round(mrp_f * (disc + (idx % 3) * 0.01) / 5) * 5
                    stock = 2 if (s_idx == 0 and idx in (3, 7, 12)) else base_stock + ((idx * 3 + s_idx) % 12)
                    cur.execute(
                        """
                        INSERT INTO shop_listings (shop_id, variant_id, price_inr, stock_qty, low_stock_threshold, is_active)
                        VALUES (%s, %s, %s, %s, 5, TRUE) RETURNING id
                        """,
                        (shop_ids[s_slug], vid, price, stock),
                    )
                    lid = cur.fetchone()[0]
                    listing_map[(s_slug, sku)] = (lid, price)
                    cur.execute(
                        """
                        INSERT INTO stock_movements (shop_listing_id, shop_id, change_qty, previous_qty, new_qty, reason, note, created_by)
                        VALUES (%s, %s, %s, 0, %s, 'initial_stock', 'Opening inventory synced', %s)
                        """,
                        (lid, shop_ids[s_slug], stock, stock, user_ids["shop@pawbazaar.in"]),
                    )

            # 8. Custom Product Requests (including 1 duplicate candidate for Admin Link-vs-Create demo)
            cur.execute(
                """
                INSERT INTO custom_product_requests
                    (shop_id, submitted_by, product_name, brand_name, pet_type_id, category_id, variant_label, proposed_price_inr, mrp_inr, initial_stock, description, image_url, status)
                VALUES
                    (%s, %s, 'Royal Canin Maxi Adult Dog Food 3000g Pack', 'Royal Canin', %s, %s, '3 kg Pack', 2180, 2350, 12, 'Large breed adult dry kibble 3kg sealed pack', '/images/prod-dog-dry-food.jpg', 'pending'),
                    (%s, %s, 'Acana Heritage Red Meat Recipe Dry Dog Food', 'Acana', %s, %s, '2 kg Pack', 2890, 3150, 8, 'Biologically appropriate red meat protein formula for adult dogs of all breeds', '/images/prod-dog-dry-food.jpg', 'pending'),
                    (%s, %s, 'Orijen Six Fish Grain-Free Dry Cat Food', 'Orijen', %s, %s, '1.8 kg Pack', 3250, 3490, 6, 'Wholeprey wild-caught fish diet for indoor and active cats', '/images/prod-cat-dry-food.jpg', 'pending')
                """,
                (
                    shop_ids["meenakshi-pet-mart"], user_ids["shop@pawbazaar.in"], pet_ids["dogs"], cat_ids["dog-food"],
                    shop_ids["koodal-paws-and-care"], user_ids["koodal@pawbazaar.in"], pet_ids["dogs"], cat_ids["dog-food"],
                    shop_ids["meenakshi-pet-mart"], user_ids["shop@pawbazaar.in"], pet_ids["cats"], cat_ids["cat-food"],
                ),
            )

            # 9. Seed 2 realistic Orders (COD) for Order Tracking & Shop Order Management
            rc_lid, rc_price = listing_map[("meenakshi-pet-mart", "RC-MAXI-3KG")]
            cur.execute(
                """
                INSERT INTO orders (order_number, customer_id, shop_id, status, payment_method, subtotal_inr, delivery_charge_inr, total_inr, distance_km, delivery_address, delivery_locality, delivery_pincode, customer_phone, notes)
                VALUES ('PB-2026-1001', %s, %s, 'out_for_delivery', 'COD', %s, 0, %s, 0.4, 'No. 14, 2nd Cross Street, Anna Nagar', 'Anna Nagar, Madurai', '625020', '+91 98421 55100', 'Call on arrival at gate')
                RETURNING id
                """,
                (user_ids["customer@pawbazaar.in"], shop_ids["meenakshi-pet-mart"], rc_price, rc_price),
            )
            o1_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO order_items (order_id, shop_listing_id, variant_id, product_name, variant_label, image_url, quantity, unit_price_inr, line_total_inr)
                VALUES (%s, %s, %s, 'Royal Canin Maxi Adult Dry Dog Food', '3 kg Pack', '/images/prod-dog-dry-food.jpg', 1, %s, %s)
                """,
                (o1_id, rc_lid, variant_ids["RC-MAXI-3KG"], rc_price, rc_price),
            )

            wh_lid, wh_price = listing_map[("koodal-paws-and-care", "WH-OCN-1.2KG")]
            cur.execute(
                """
                INSERT INTO orders (order_number, customer_id, shop_id, status, payment_method, subtotal_inr, delivery_charge_inr, total_inr, distance_km, delivery_address, delivery_locality, delivery_pincode, customer_phone, notes)
                VALUES ('PB-2026-1002', %s, %s, 'delivered', 'COD', %s, 20, %s, 1.1, 'No. 14, 2nd Cross Street, Anna Nagar', 'Anna Nagar, Madurai', '625020', '+91 98421 55100', 'Leave with security if away')
                RETURNING id
                """,
                (user_ids["customer@pawbazaar.in"], shop_ids["koodal-paws-and-care"], wh_price * 2, wh_price * 2 + 20),
            )
            o2_id = cur.fetchone()[0]
            cur.execute(
                """
                INSERT INTO order_items (order_id, shop_listing_id, variant_id, product_name, variant_label, image_url, quantity, unit_price_inr, line_total_inr)
                VALUES (%s, %s, %s, 'Whiskas Adult (+1 Year) Ocean Fish Dry Cat Food', '1.2 kg Pack', '/images/prod-cat-dry-food.jpg', 2, %s, %s)
                """,
                (o2_id, wh_lid, variant_ids["WH-OCN-1.2KG"], wh_price, wh_price * 2),
            )

            # 10. Services Directory (Pet-First Filtering!)
            services_spec = [
                (
                    "Paws & Bubbles Luxury Pet Spa",
                    "paws-and-bubbles-pet-spa",
                    "grooming",
                    ["dogs", "cats"],
                    "Full-service hygienic pet grooming studio offering breed-specific haircuts, medicated anti-tick baths, de-shedding, nail trimming, and gentle cat spa sessions.",
                    "24, 80 Feet Road, Anna Nagar",
                    "Anna Nagar",
                    "625020",
                    9.9248,
                    78.1482,
                    "+91 98421 66100",
                    "9:30 AM – 8:00 PM (Tue–Sun)",
                    699,
                    4.9,
                    164,
                    "/images/services-grooming-banner.jpg",
                    [{"name": "Bath & Blow Dry", "price": 699}, {"name": "Full Breed Grooming", "price": 1299}, {"name": "Anti-Tick Spa", "price": 899}],
                ),
                (
                    "Velvet Coat Cat & Small Pet Grooming Lounge",
                    "velvet-coat-cat-grooming",
                    "grooming",
                    ["cats", "small-pets"],
                    "Quiet, dog-free stress-free grooming lounge designed exclusively for Persian cats, British Shorthairs, and rabbits with low-noise dryers.",
                    "12, Lake View Road, KK Nagar",
                    "KK Nagar",
                    "625020",
                    9.9341,
                    78.1445,
                    "+91 93610 44210",
                    "10:00 AM – 7:30 PM",
                    799,
                    4.8,
                    92,
                    "/images/services-grooming-banner.jpg",
                    [{"name": "Persian De-Matting & Bath", "price": 999}, {"name": "Sanitary Trim & Nail Clip", "price": 499}],
                ),
                (
                    "Sanchu Animal Hospital — Madurai",
                    "sanchu-animal-hospital-madurai",
                    "veterinary",
                    ["dogs", "cats", "birds", "small-pets"],
                    "24/7 multi-specialty veterinary hospital offering consultations, vaccinations, digital X-ray, blood diagnostics, dental care, and emergency surgery.",
                    "Plot 5/11, 80 Feet Road, Deputy Collector Colony, KK Nagar",
                    "KK Nagar",
                    "625020",
                    9.9328,
                    78.1430,
                    "+91 99405 16550",
                    "Open 24 Hours",
                    400,
                    4.8,
                    312,
                    "/images/pet-vet.jpg",
                    [{"name": "General Consultation", "price": 400}, {"name": "Annual Vaccination Package", "price": 1450}],
                ),
                (
                    "S.S. Pet Clinic & Vaccination Center",
                    "ss-pet-clinic-madurai",
                    "veterinary",
                    ["dogs", "cats", "birds"],
                    "Trusted Madurai veterinary clinic known for gentle puppy vaccinations, dermatology care, deworming schedules, and avian health checkups.",
                    "33, 70 Feet Road, Ellis Nagar",
                    "Ellis Nagar",
                    "625016",
                    9.9145,
                    78.1032,
                    "+91 98421 88901",
                    "9:00 AM – 1:30 PM, 5:00 PM – 9:00 PM",
                    350,
                    4.7,
                    420,
                    "/images/pet-vet.jpg",
                    [{"name": "Clinic Consultation", "price": 350}, {"name": "Puppy 7-in-1 Vaccine", "price": 950}],
                ),
                (
                    "Pet Pluz Veterinary & Grooming Studio",
                    "pet-pluz-vet-grooming",
                    "grooming",
                    ["dogs", "cats"],
                    "Combined vet-supervised grooming studio and pet care center in KK Nagar with organic coat spas and home pickup available.",
                    "Plot 608, 4th Cross Lane, KK Nagar West",
                    "KK Nagar",
                    "625020",
                    9.9332,
                    78.1401,
                    "+91 93610 80788",
                    "9:30 AM – 8:30 PM",
                    649,
                    4.7,
                    118,
                    "/images/services-grooming-banner.jpg",
                    [{"name": "Essential Bath & Nail Trim", "price": 649}, {"name": "Full Grooming + Ear Care", "price": 1199}],
                ),
                (
                    "GreenTail Pet Hostel & Daycare",
                    "greentail-pet-hostel",
                    "boarding",
                    ["dogs", "cats"],
                    "Cage-free air-conditioned pet boarding and daytime play lounge with 24/7 CCTV updates, supervised lawn time, and vet-on-call.",
                    "78, Alagar Kovil Main Road, Tallakulam",
                    "Tallakulam",
                    "625002",
                    9.9412,
                    78.1322,
                    "+91 94433 21099",
                    "7:00 AM – 9:00 PM (Check-in)",
                    650,
                    4.8,
                    105,
                    "/images/service-boarding.jpg",
                    [{"name": "Daycare (8 hrs)", "price": 450}, {"name": "Overnight AC Boarding", "price": 650}],
                ),
                (
                    "Madurai Canine Academy & Obedience",
                    "madurai-canine-academy",
                    "training",
                    ["dogs"],
                    "Positive-reinforcement puppy socialization, leash manners, basic obedience, and behavior coaching at home or academy grounds.",
                    "19, Mattuthavani Ring Road, Vandiyur",
                    "Vandiyur",
                    "625020",
                    9.9295,
                    78.1650,
                    "+91 97890 54321",
                    "6:30 AM – 7:00 PM",
                    999,
                    4.9,
                    84,
                    "/images/service-boarding.jpg",
                    [{"name": "Home Evaluation Session", "price": 999}, {"name": "4-Week Puppy Foundation", "price": 5500}],
                ),
                (
                    "AquaCare Madurai Tank Maintenance",
                    "aquacare-madurai",
                    "grooming",
                    ["fish"],
                    "Professional home aquarium deep-cleaning, water parameter testing, live planted tank scaping, and filter servicing across Madurai.",
                    "55, Bypass Road, Ponmeni",
                    "Bypass Road",
                    "625016",
                    9.9205,
                    78.0980,
                    "+91 98940 33112",
                    "9:00 AM – 7:00 PM",
                    599,
                    4.7,
                    63,
                    "/images/pet-fish.jpg",
                    [{"name": "Nano / Medium Tank Service", "price": 599}, {"name": "Large Aquarium Deep Clean", "price": 1199}],
                ),
            ]
            for sv in services_spec:
                cur.execute(
                    """
                    INSERT INTO services
                        (name, slug, service_type, supported_pet_slugs, description, address, locality, city, pincode, latitude, longitude, phone, open_hours, starting_price_inr, rating, review_count, image_url, packages_json)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, 'Madurai', %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (*sv[:16], json.dumps(sv[16])),
                )

            # 11. Sample My Pets & Health Records for Customer
            cur.execute(
                """
                INSERT INTO user_pets (user_id, name, pet_type_id, breed, age_months, weight_kg, gender, image_url, notes)
                VALUES
                    (%s, 'Bruno', %s, 'Golden Labrador Retriever', 28, 29.4, 'Male', '/images/pet-dog.jpg', 'Loves Royal Canin Maxi Adult and evening walks in Anna Nagar.'),
                    (%s, 'Milo', %s, 'British Shorthair', 15, 4.3, 'Male', '/images/pet-cat.jpg', 'Indoor cat; prefers Ocean Fish dry food and Tuna in Jelly.')
                RETURNING id
                """,
                (user_ids["customer@pawbazaar.in"], pet_ids["dogs"], user_ids["customer@pawbazaar.in"], pet_ids["cats"]),
            )
            bruno_id = cur.fetchone()[0]
            cur.execute("SELECT id FROM user_pets WHERE name = 'Milo' AND user_id = %s", (user_ids["customer@pawbazaar.in"],))
            milo_id = cur.fetchone()[0]

            today = date.today()
            health_records = [
                (bruno_id, "vaccination", "Annual Anti-Rabies Booster", today + timedelta(days=9), False, "Due", "Schedule at Sanchu Animal Hospital, KK Nagar"),
                (bruno_id, "medication", "Monthly Tick & Flea Chewable (Simparica)", today + timedelta(days=4), False, "Monthly", "Give after evening meal"),
                (bruno_id, "weight", "Weight Check-in", today - timedelta(days=5), True, "29.4 kg", "Ideal adult Labrador weight range"),
                (bruno_id, "appointment", "Full Grooming & De-Shedding", today + timedelta(days=14), False, "11:00 AM", "Paws & Bubbles Pet Spa, Anna Nagar"),
                (milo_id, "vaccination", "FVRCP Annual Vaccine", today - timedelta(days=40), True, "Completed", "Next booster in 11 months"),
                (milo_id, "weight", "Weight Check-in", today - timedelta(days=7), True, "4.3 kg", "Healthy coat and appetite"),
            ]
            for hr in health_records:
                cur.execute(
                    """
                    INSERT INTO pet_health_records (pet_id, record_type, title, due_date, completed, value_text, notes)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    hr,
                )

            # 12. Initial Audit Logs
            cur.execute(
                """
                INSERT INTO audit_logs (actor_user_id, actor_role, action, entity_type, entity_id, details_json)
                VALUES
                    (%s, 'admin', 'shop_approved', 'shop', %s, '{"shop_name": "Meenakshi Pet Mart", "city": "Madurai"}'),
                    (%s, 'admin', 'catalog_seeded', 'master_product', %s, '{"total_products": 18, "region": "Madurai"}')
                """,
                (
                    user_ids["admin@pawbazaar.in"], shop_ids["meenakshi-pet-mart"],
                    user_ids["admin@pawbazaar.in"], product_ids["royal-canin-maxi-adult-dry-dog-food"],
                ),
            )

            conn.commit()
            print("Seed completed successfully!")


if __name__ == "__main__":
    run_seed()
