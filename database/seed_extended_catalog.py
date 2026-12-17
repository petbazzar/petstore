import os
import json
import random
import psycopg

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://pawbazaar:pawbazaar_dev_password@localhost:5432/pawbazaar",
)

EXTRA_CATEGORIES = [
    ("cats", "Cat Treats & Creamy Snacks", "cat-treats", "Lickable purees, tuna bites & hairball treats", "/images/prod-cat-wet-food.jpg", 11),
    ("cats", "Cat Toys & Scratchers", "cat-toys", "Sisal scratching posts, catnip mice & teaser wands", "/images/prod-toys-bed.jpg", 12),
    ("birds", "Bird Cages & Perches", "bird-accessories", "Natural wood perches, swings, feeders & mineral blocks", "/images/prod-toys-bed.jpg", 13),
    ("fish", "Aquarium Filters & Water Care", "aquarium-care", "Internal filters, oxygenators & water conditioners", "/images/prod-bird-fish-food.jpg", 14),
    ("small-pets", "Small Pet Food & Hay", "small-pet-food", "Timothy hay, rabbit pellets & hamster seed blends", "/images/prod-bird-fish-food.jpg", 15),
    ("small-pets", "Small Pet Bedding & Care", "small-pet-care", "Dust-free wood shavings, water bottles & hideouts", "/images/prod-cat-litter.jpg", 16),
]

EXTRA_BRANDS = [
    ("Orijen", "orijen", "Biologically appropriate high-protein pet nutrition"),
    ("Acana", "acana", "Heritage & region-inspired grain-free dog and cat food"),
    ("SmartHeart", "smartheart", "Balanced everyday dog and cat nutrition"),
    ("Purepet", "purepet", "Affordable everyday nutrition for Indian pets"),
    ("Cesar", "cesar", "Gourmet wet trays crafted for small breed dogs"),
    ("JerHigh", "jerhigh", "Real chicken meat jerky treats made in Thailand"),
    ("Gnawlers", "gnawlers", "Calcium bones and functional dental chews"),
    ("Captain Zack", "captain-zack", "Paraben-free natural grooming for Indian climates"),
    ("Virbac", "virbac", "Veterinary dermatology and nutritional supplements"),
    ("Kong", "kong", "Ultra-durable natural rubber chew & enrichment toys"),
    ("Catsan", "catsan", "Hygienic ultra-clumping mineral cat litter"),
    ("Emily Pets", "emily-pets", "Flushable plant-based tofu cat litter"),
    ("Savic", "savic", "Belgian pet accessories, litter trays & bottles"),
    ("Versele-Laga", "versele-laga", "European bird & small pet seed nutrition"),
    ("Hikari", "hikari", "Japanese specialty pellets for betta & tropical fish"),
    ("Tetra", "tetra", "Complete aquarium nutrition & water care"),
    ("Seachem", "seachem", "Aquarium water conditioners & biological care"),
    ("Sobo", "sobo", "Reliable aquarium internal filters & air pumps"),
    ("Chipsi", "chipsi", "Dust-free softwood bedding for rabbits & hamsters"),
    ("Foodie Puppies", "foodie-puppies", "Everyday pet harnesses, leashes & bird perches"),
]

# (slug, name, brand_slug, pet_slug, cat_slug, desc, image_url, tags, is_featured, specs, variants)
# variant: (sku, label, weight_grams, mrp_inr)
EXTENDED_PRODUCTS = [
    # --- DOGS ---
    (
        "royal-canin-golden-retriever-puppy",
        "Royal Canin Golden Retriever Puppy Dry Dog Food",
        "royal-canin", "dogs", "dog-food",
        "Breed-specific puppy nutrition tailored for Golden Retrievers up to 15 months with borage oil and EPA/DHA for coat and skin barrier support.",
        "/images/prod-puppy-food.jpg", ["Puppy", "Breed Specific", "Bestseller"], True,
        {"Life Stage": "Puppy (Up to 15 Months)", "Breed": "Golden Retriever", "Main Protein": "Dehydrated Poultry"},
        [("RC-GRP-3KG", "3 kg Pack", 3000, 3150), ("RC-GRP-12KG", "12 kg Pack", 12000, 10800)],
    ),
    (
        "royal-canin-mini-adult-dry-dog-food",
        "Royal Canin Mini Adult Dry Dog Food",
        "royal-canin", "dogs", "dog-food",
        "Adapted energy content for small breed dogs (1–10 kg) like Shih Tzu, Pomeranian, and Pug with L-carnitine for healthy weight.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Small Breed", "Bestseller"], False,
        {"Life Stage": "Adult (10m - 8y)", "Breed Size": "Small (1-10 kg)", "Key Benefit": "Coat & Weight"},
        [("RC-MA-2KG", "2 kg Pack", 2000, 1950), ("RC-MA-4KG", "4 kg Pack", 4000, 3550), ("RC-MA-8KG", "8 kg Pack", 8000, 6450)],
    ),
    (
        "pedigree-puppy-chicken-milk-dry-food",
        "Pedigree Puppy Chicken & Milk Dry Dog Food",
        "pedigree", "dogs", "dog-food",
        "Wholesome puppy kibble enriched with DHA for brain development, calcium for strong bones, and vitamin E for immunity.",
        "/images/prod-puppy-food.jpg", ["Puppy", "Value Pack", "Bestseller"], True,
        {"Life Stage": "Puppy (3-18 Months)", "Flavor": "Chicken & Milk", "Key Benefit": "Growth & Immunity"},
        [("PED-PUP-1.2KG", "1.2 kg Pack", 1200, 330), ("PED-PUP-3KG", "3 kg Pack", 3000, 790), ("PED-PUP-10KG", "10 kg Pack", 10000, 2390)],
    ),
    (
        "drools-focus-puppy-super-premium",
        "Drools Focus Puppy Super Premium Dry Dog Food",
        "drools", "dogs", "dog-food",
        "Real chicken as #1 ingredient with zero corn, wheat, or soya. Formulated for optimal digestion and shiny coat in growing puppies.",
        "/images/prod-puppy-food.jpg", ["Puppy", "High Protein", "No Corn/Wheat"], True,
        {"Life Stage": "Puppy", "Main Ingredient": "Real Chicken", "Formula": "Super Premium"},
        [("DRL-FP-1.2KG", "1.2 kg Pack", 1200, 560), ("DRL-FP-4KG", "4 kg Pack", 4000, 1650), ("DRL-FP-12KG", "12 kg Pack", 12000, 4450)],
    ),
    (
        "acana-adult-dog-heritage-grain-free",
        "Acana Heritage Adult Dog Grain-Free Dry Food",
        "acana", "dogs", "dog-food",
        "60% free-run chicken, wild flounder, and cage-free eggs paired with 40% whole fruits and botanicals for peak canine vitality.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Grain-Free", "High Protein"], True,
        {"Life Stage": "Adult All Breeds", "Diet": "Grain-Free", "Origin": "Canada"},
        [("ACN-AD-2KG", "2 kg Pack", 2000, 2450), ("ACN-AD-6KG", "6 kg Pack", 6000, 6200), ("ACN-AD-11.4KG", "11.4 kg Pack", 11400, 9950)],
    ),
    (
        "orijen-original-biologically-appropriate-dog",
        "Orijen Original High-Protein Dry Dog Food",
        "orijen", "dogs", "dog-food",
        "85% quality animal ingredients including fresh chicken, turkey, and wild-caught fish for unmatched lean muscle support.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Grain-Free", "High Protein"], False,
        {"Life Stage": "All Life Stages", "Protein": "38% Crude Protein", "Diet": "Grain-Free"},
        [("ORJ-OG-2KG", "2 kg Pack", 2000, 2850), ("ORJ-OG-6KG", "6 kg Pack", 6000, 7450)],
    ),
    (
        "smartheart-adult-roast-beef-dog-food",
        "SmartHeart Adult Roast Beef Dry Dog Food",
        "smartheart", "dogs", "dog-food",
        "Enhanced brain function with DHA and choline, balanced Omega 3 & 6 fatty acids for healthy skin and lustrous coat.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Value Pack"], False,
        {"Life Stage": "Adult", "Flavor": "Roast Beef", "Key Benefit": "Healthy Heart & Coat"},
        [("SMH-RB-3KG", "3 kg Pack", 3000, 820), ("SMH-RB-10KG", "10 kg Pack", 10000, 2490)],
    ),
    (
        "purepet-chicken-veg-adult-dog-food",
        "Purepet Chicken & Vegetable Adult Dog Food",
        "purepet", "dogs", "dog-food",
        "Daily balanced nutrition with essential vitamins, minerals, and prebiotics for healthy gut and everyday energy.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Economy"], False,
        {"Life Stage": "Adult", "Flavor": "Chicken & Veg", "Budget": "Everyday Value"},
        [("PUR-AD-3KG", "3 kg Pack", 3000, 560), ("PUR-AD-10KG", "10 kg Pack", 10000, 1599), ("PUR-AD-20KG", "20 kg Kennel Pack", 20000, 2990)],
    ),
    (
        "royal-canin-mini-puppy-gravy-pouches",
        "Royal Canin Mini Puppy Wet Gravy Pouches (Pack of 12)",
        "royal-canin", "dogs", "dog-food",
        "Tender chunks in savory gravy specifically formulated to support immune system health and high energy needs of small breed puppies.",
        "/images/prod-dog-wet-food.jpg", ["Puppy", "Wet Food", "Small Breed"], False,
        {"Life Stage": "Puppy (2-10 Months)", "Texture": "Chunks in Gravy", "Pack": "12 x 85g"},
        [("RC-MPG-12", "12 x 85g Box", 1020, 1440)],
    ),
    (
        "cesar-gourmet-lamb-wet-dog-tray",
        "Cesar Gourmet Lamb & Vegetables Wet Dog Food Trays",
        "cesar", "dogs", "dog-food",
        "Japanese-inspired culinary wet dog meal crafted with tender Australian lamb and garden vegetables for fussy small breeds.",
        "/images/prod-dog-wet-food.jpg", ["Adult", "Wet Food", "Small Breed"], False,
        {"Life Stage": "Adult", "Flavor": "Lamb & Vegetables", "Pack": "100g Trays"},
        [("CSR-LMB-6", "Pack of 6 x 100g", 600, 690), ("CSR-LMB-12", "Pack of 12 x 100g", 1200, 1320)],
    ),
    (
        "jerhigh-real-chicken-strips-treats",
        "JerHigh Real Chicken Meat Strips Dog Treats",
        "jerhigh", "dogs", "dog-treats",
        "Soft, chewy jerky strips made from real human-grade chicken breast. Ideal for positive reinforcement training and daily rewards.",
        "/images/prod-dog-treats.jpg", ["Adult", "Puppy", "Training Treats", "Bestseller"], True,
        {"Flavor": "Real Chicken", "Texture": "Soft Strips", "Use": "Training & Reward"},
        [("JRH-CHK-70G", "70g Pouch", 70, 185), ("JRH-CHK-400G", "400g Value Pack", 400, 790)],
    ),
    (
        "gnawlers-calcium-milk-bone-chews",
        "Gnawlers Calcium Milk Bone Dental Dog Chews",
        "gnawlers", "dogs", "dog-treats",
        "Crunchy calcium-rich milk bones that help scrub plaque, massage gums, and strengthen jaw muscles while keeping dogs happily occupied.",
        "/images/prod-dog-treats.jpg", ["Dental Care", "Calcium Rich"], False,
        {"Flavor": "Milk & Calcium", "Benefit": "Tartar & Plaque Control"},
        [("GNW-CMB-35", "Jar of 35 Bones (270g)", 270, 395), ("GNW-CMB-70", "Jar of 70 Bones (540g)", 540, 720)],
    ),
    (
        "captain-zack-zoey-conditioning-shampoo",
        "Captain Zack Zoey's Coat Conditioning Dog Shampoo",
        "captain-zack", "dogs", "grooming-bath",
        "pH-balanced, paraben-free botanical shampoo with oat extract, aloe vera, and jojoba oil for soft, tangle-free fur in Madurai's warm weather.",
        "/images/prod-grooming-shampoo.jpg", ["Organic", "Grooming", "Sensitive Skin"], False,
        {"Key Ingredients": "Oats, Aloe Vera, Jojoba", "Paraben Free": "Yes", "Suitable For": "Dogs & Puppies"},
        [("CPZ-ZOY-200ML", "200 ml Bottle", 200, 349), ("CPZ-ZOY-500ML", "500 ml Bottle", 500, 699)],
    ),
    (
        "himalaya-liv52-pet-drops-tonic",
        "Himalaya Liv.52 Pet Liquid Liver & Appetite Tonic",
        "himalaya", "dogs", "health-supplements",
        "Trusted herbal hepatoprotective tonic that promotes appetite, healthy digestion, and liver regeneration in dogs and cats.",
        "/images/prod-supplements.jpg", ["Vet Recommended", "Organic", "Bestseller"], True,
        {"Type": "Herbal Liquid Tonic", "Benefit": "Liver & Appetite Support", "Pets": "Dogs & Cats"},
        [("HIM-LIV-100ML", "100 ml Bottle", 100, 175), ("HIM-LIV-200ML", "200 ml Bottle", 200, 290)],
    ),
    (
        "virbac-nutrich-skin-coat-supplement",
        "Virbac Nutrich Skin & Coat Nutritional Tablets",
        "virbac", "dogs", "health-supplements",
        "Veterinary-grade biotin, zinc, amino acids, and vitamin supplement to reduce excessive shedding and restore coat gloss.",
        "/images/prod-supplements.jpg", ["Vet Diet", "Skin & Coat"], False,
        {"Format": "Palatable Tablets", "Key Actives": "Biotin, Zinc, Omega"},
        [("VRB-NTR-60", "60 Tablets Bottle", 120, 440)],
    ),
    (
        "kong-classic-red-rubber-chew-toy",
        "KONG Classic Natural Red Rubber Chew & Treat Toy",
        "kong", "dogs", "beds-toys",
        "Vet-recommended ultra-durable natural rubber toy with unpredictable bounce; stuff with peanut butter or kibble to relieve boredom.",
        "/images/prod-toys-bed.jpg", ["Bestseller", "Heavy Chewer", "Enrichment"], True,
        {"Material": "Natural Red Rubber", "Benefit": "Mental Enrichment & Dental"},
        [("KNG-CLS-M", "Medium (7-16 kg dogs)", 180, 995), ("KNG-CLS-L", "Large (13-30 kg dogs)", 260, 1295)],
    ),
    (
        "foodie-puppies-retractable-dog-leash",
        "Foodie Puppies Heavy-Duty Retractable Dog Leash (5m)",
        "foodie-puppies", "dogs", "walk-gear",
        "Ergonomic anti-slip grip with one-touch brake and lock button, tangle-free nylon tape extending up to 5 meters for safe morning walks.",
        "/images/prod-harness-leash.jpg", ["Walk Gear", "Heavy Duty"], False,
        {"Length": "5 Meters", "Max Dog Weight": "Up to 30 kg", "Lock": "One-Button Brake"},
        [("FP-RL-5M", "5 Meter Retractable (Forest Green)", 350, 749)],
    ),

    # --- CATS ---
    (
        "whiskas-kitten-ocean-fish-milk-dry",
        "Whiskas Kitten (2-12 Months) Ocean Fish & Milk Dry Food",
        "whiskas", "cats", "cat-food",
        "Crispy milk-filled pockets enriched with colostrum nutrients, DHA, calcium, and taurine for healthy kitten growth and bright eyes.",
        "/images/prod-cat-dry-food.jpg", ["Kitten", "Bestseller"], True,
        {"Life Stage": "Kitten (2-12 Months)", "Flavor": "Ocean Fish & Milk", "Key Nutrient": "Taurine & DHA"},
        [("WHK-KIT-450G", "450g Pack", 450, 235), ("WHK-KIT-1.1KG", "1.1 kg Pack", 1100, 485), ("WHK-KIT-3KG", "3 kg Pack", 3000, 1190)],
    ),
    (
        "royal-canin-fit-32-adult-cat-food",
        "Royal Canin Fit 32 Balanced Adult Dry Cat Food",
        "royal-canin", "cats", "cat-food",
        "Balanced nutrition with 52 nutrients for moderately active adult cats, helping maintain ideal body weight and reduce hairballs.",
        "/images/prod-cat-dry-food.jpg", ["Adult", "Hairball Control", "Vet Recommended"], False,
        {"Life Stage": "Adult (1-7 Years)", "Benefit": "Ideal Weight & Hairball Control"},
        [("RC-F32-400G", "400g Pack", 400, 520), ("RC-F32-2KG", "2 kg Pack", 2000, 2150), ("RC-F32-4KG", "4 kg Pack", 4000, 3950)],
    ),
    (
        "farmina-matisse-salmon-tuna-cat-food",
        "Farmina Matisse Salmon & Tuna Adult Dry Cat Food",
        "farmina-nd", "cats", "cat-food",
        "Italian super-premium kibble rich in Omega-3 from wild salmon and tuna with controlled urinary pH support and high digestibility.",
        "/images/prod-cat-dry-food.jpg", ["Adult", "High Protein", "Urinary Care"], True,
        {"Life Stage": "Adult Cats", "Flavor": "Salmon & Tuna", "Origin": "Italy"},
        [("FRM-MT-1.5KG", "1.5 kg Pack", 1500, 1490), ("FRM-MT-10KG", "10 kg Pack", 10000, 7950)],
    ),
    (
        "meo-adult-tuna-dry-cat-food",
        "Me-O Adult Tuna Dry Cat Food",
        "me-o", "cats", "cat-food",
        "Specially formulated to prevent FLUTD (Feline Lower Urinary Tract Disease), enriched with Vitamin C and taurine for eye vision.",
        "/images/prod-cat-dry-food.jpg", ["Adult", "Value Pack", "Bestseller"], False,
        {"Life Stage": "Adult", "Flavor": "Tuna", "Benefit": "Low Sodium & FLUTD Care"},
        [("MEO-TUN-1.2KG", "1.2 kg Pack", 1200, 440), ("MEO-TUN-3KG", "3 kg Pack", 3000, 1020), ("MEO-TUN-7KG", "7 kg Pack", 7000, 2180)],
    ),
    (
        "purepet-ocean-fish-adult-cat-food",
        "Purepet Ocean Fish Adult Dry Cat Food",
        "purepet", "cats", "cat-food",
        "Complete everyday cat food infused with real ocean fish, prebiotics, and organic minerals for urinary tract health.",
        "/images/prod-cat-dry-food.jpg", ["Adult", "Economy"], False,
        {"Life Stage": "Adult", "Flavor": "Ocean Fish"},
        [("PUR-CAT-1.2KG", "1.2 kg Pack", 1200, 260), ("PUR-CAT-7KG", "7 kg Value Pack", 7000, 1320)],
    ),
    (
        "whiskas-adult-tuna-jelly-wet-pouches",
        "Whiskas Adult Tuna in Jelly Wet Cat Food (Pack of 12)",
        "whiskas", "cats", "cat-food",
        "Succulent tuna chunks in hydrating jelly that supports urinary tract hydration and delivers 100% complete daily cat nutrition.",
        "/images/prod-cat-wet-food.jpg", ["Adult", "Wet Food", "Bestseller"], False,
        {"Life Stage": "Adult (1+ Years)", "Flavor": "Tuna in Jelly", "Pack": "12 x 85g"},
        [("WHK-TNJ-12", "Pack of 12 x 85g", 1020, 600), ("WHK-TNJ-24", "Carton of 24 x 85g", 2040, 1140)],
    ),
    (
        "meo-creamy-cat-treats-salmon",
        "Me-O Creamy Lickable Cat Treats — Salmon Flavor",
        "me-o", "cats", "cat-treats",
        "Irresistible creamy puree sachets enriched with taurine, green tea extract, and Omega-6 for bonding and hand-feeding cats.",
        "/images/prod-cat-wet-food.jpg", ["Adult", "Kitten", "Bestseller"], True,
        {"Flavor": "Salmon", "Format": "Lickable Puree Sachets (4 x 15g)"},
        [("MEO-CRM-4", "Pack of 4 Sachets (60g)", 60, 145), ("MEO-CRM-12", "Value Bundle (12 Sachets)", 180, 410)],
    ),
    (
        "catsan-ultra-clumping-bentonite-litter",
        "Catsan Ultra Clumping Bentonite Cat Litter",
        "catsan", "cats", "cat-litter",
        "Fine natural clay granules that form rock-solid, easy-to-scoop clumps instantly while locking away ammonia odors for days.",
        "/images/prod-cat-litter.jpg", ["Clumping", "Odor Control", "Bestseller"], True,
        {"Type": "Natural Clay Bentonite", "Dust": "99% Dust-Free"},
        [("CTS-ULT-5L", "5 Liter Pack", 4500, 620), ("CTS-ULT-10L", "10 Liter Pack", 9000, 1150)],
    ),
    (
        "emily-pets-lavender-tofu-cat-litter",
        "Emily Pets Flushable Lavender Tofu Cat Litter",
        "emily-pets", "cats", "cat-litter",
        "100% biodegradable plant-based pea-fiber pellets that clump fast, track zero dust, and can be safely flushed in small amounts.",
        "/images/prod-cat-litter.jpg", ["Organic", "Clumping", "Flushable"], False,
        {"Material": "Natural Tofu Pea Fiber", "Scent": "Mild Lavender", "Flushable": "Yes"},
        [("EMP-TF-6L", "6 Liter (2.5 kg)", 2500, 690), ("EMP-TF-12L", "Twin Pack 12L (5 kg)", 5000, 1290)],
    ),
    (
        "savic-hooded-cat-litter-tray-scoop",
        "Savic Nestor Hooded Cat Litter Box with Carbon Filter & Scoop",
        "savic", "cats", "cat-litter",
        "Privacy-hooded Belgian litter tray with swing door, foldable front panel for quick scooping, and replaceable odor-trapping filter.",
        "/images/prod-cat-litter.jpg", ["Odor Control", "Accessories"], False,
        {"Origin": "Belgium", "Includes": "Carbon Filter & Scoop", "Dimensions": "56 x 39 x 38.5 cm"},
        [("SVC-NST-STD", "Standard Hooded Box", 1800, 2350)],
    ),
    (
        "trixie-sisal-cat-scratching-post",
        "Trixie Junior Sisal Cat Scratching Post with Plush Ball",
        "trixie", "cats", "cat-toys",
        "Natural sisal-wrapped vertical scratching post with soft plush base and hanging pom-pom toy to protect your home furniture.",
        "/images/prod-toys-bed.jpg", ["Adult", "Kitten", "Enrichment"], False,
        {"Height": "50 cm", "Material": "Natural Sisal & Plush"},
        [("TRX-SCR-50", "50 cm Post (Beige/Forest)", 1600, 1290)],
    ),

    # --- BIRDS ---
    (
        "boltz-cockatiel-lovebird-seed-mix",
        "Boltz Cockatiel & Lovebird Natural Seed Mix",
        "boltz", "birds", "bird-food",
        "Nutrient-rich mix of striped sunflower seeds, yellow millet, safflower, and flaxseeds for vibrant plumage in cockatiels and lovebirds.",
        "/images/prod-bird-fish-food.jpg", ["Organic", "Bestseller"], False,
        {"Birds": "Cockatiels, Lovebirds, Conures", "Ingredients": "Millets, Sunflower, Oats"},
        [("BLZ-CKL-1.2KG", "1.2 kg Pouch", 1200, 349), ("BLZ-CKL-2.5KG", "2.5 kg Value Pack", 2500, 649)],
    ),
    (
        "versele-laga-prestige-budgies-mix",
        "Versele-Laga Prestige Budgies Complete Seed Blend",
        "versele-laga", "birds", "bird-food",
        "Belgian-crafted high-germination seed mixture with panicum, canary seed, and white millet tailored for budgerigars.",
        "/images/prod-bird-fish-food.jpg", ["Imported", "High Nutrition"], True,
        {"Birds": "Budgies / Parakeets", "Origin": "Belgium"},
        [("VSL-BDG-1KG", "1 kg Pack", 1000, 495), ("VSL-BDG-4KG", "4 kg Breeder Pack", 4000, 1690)],
    ),
    (
        "boltz-cuttlefish-bone-calcium-block",
        "Boltz Natural Cuttlefish Bone Calcium & Beak Trimmer (Pack of 4)",
        "boltz", "birds", "bird-accessories",
        "100% sun-dried natural marine cuttlebone providing bioavailable calcium for strong eggshells, bones, and healthy beak conditioning.",
        "/images/prod-bird-fish-food.jpg", ["Calcium Rich", "Organic"], False,
        {"Suitable For": "Budgies, Finches, Cockatiels, Parrots", "Pack": "4 Pieces with Clip"},
        [("BLZ-CFB-4", "Pack of 4 Cuttlebones", 150, 220)],
    ),
    (
        "foodie-puppies-wooden-bird-perch-swing",
        "Foodie Puppies Natural Neem Wood Bird Perch & Swing Set",
        "foodie-puppies", "birds", "bird-accessories",
        "Safe, untreated natural wood perch and hanging swing with stainless-steel wing nuts for cage enrichment and foot exercise.",
        "/images/prod-toys-bed.jpg", ["Organic", "Enrichment"], False,
        {"Material": "Natural Wood & Steel", "Includes": "1 Perch + 1 Swing"},
        [("FP-BPR-SET", "2-Piece Cage Perch Set", 250, 360)],
    ),

    # --- FISH & AQUATICS ---
    (
        "hikari-betta-bio-gold-pellets",
        "Hikari Betta Bio-Gold Floating Micro Pellets",
        "hikari", "fish", "fish-food",
        "Japanese daily diet with Astaxanthin and spirulina that brings out brilliant fin colors in Betta fish without clouding tank water.",
        "/images/prod-bird-fish-food.jpg", ["Aquatics", "Color Enhancer", "Bestseller"], True,
        {"Fish Type": "Betta / Fighter Fish", "Type": "Floating Micro Pellets", "Origin": "Japan"},
        [("HKR-BTA-20G", "20g Resealable Pouch", 20, 390)],
    ),
    (
        "tetrabits-complete-discus-tropical-granules",
        "TetraBits Complete Tropical & Discus Slow-Sinking Granules",
        "tetra", "fish", "fish-food",
        "BioActive formula with natural color enhancers and stabilized Vitamin C for Discus, Angelfish, Tetras, and community aquariums.",
        "/images/prod-bird-fish-food.jpg", ["Aquatics", "Color Enhancer"], False,
        {"Fish Type": "Discus, Tetras, Tropical", "Type": "Slow-Sinking Granules"},
        [("TTR-BTS-93G", "93g Jar (300 ml)", 93, 460), ("TTR-BTS-300G", "300g Jar (1000 ml)", 300, 1190)],
    ),
    (
        "sobo-internal-aquarium-filter-wp1000f",
        "Sobo WP-1000F Internal Aquarium Filter & Oxygenator (650 L/H)",
        "sobo", "fish", "aquarium-care",
        "Quiet submersible biological & mechanical sponge filter with venturi oxygen tube suitable for 1.5 ft to 2.5 ft freshwater tanks.",
        "/images/prod-bird-fish-food.jpg", ["Aquatics", "Equipment"], False,
        {"Flow Rate": "650 L/Hr", "Power": "15W", "Tank Size": "Up to 100 Liters"},
        [("SBO-1000F", "WP-1000F (15W Filter)", 450, 590)],
    ),
    (
        "seachem-prime-water-conditioner",
        "Seachem Prime Concentrated Aquarium Water Conditioner",
        "seachem", "fish", "aquarium-care",
        "Removes chlorine, chloramine, and detoxifies ammonia and nitrites instantly. Ultra-concentrated: 5 ml treats 200 liters of tap water.",
        "/images/prod-supplements.jpg", ["Aquatics", "Vet Recommended"], False,
        {"Type": "Concentrated Conditioner", "Dosage": "5 ml per 200L"},
        [("SCM-PRM-100ML", "100 ml Bottle", 130, 580), ("SCM-PRM-250ML", "250 ml Bottle", 300, 1090)],
    ),

    # --- SMALL PETS ---
    (
        "boltz-natural-timothy-hay-rabbits",
        "Boltz 100% Natural Sun-Cured Timothy Hay for Rabbits & Guinea Pigs",
        "boltz", "small-pets", "small-pet-food",
        "High-fiber, low-calcium long-strand Timothy hay essential for continuous gut motility and natural molar wear in rabbits & guinea pigs.",
        "/images/prod-bird-fish-food.jpg", ["Small Pet", "Organic", "Bestseller"], True,
        {"Pets": "Rabbits, Guinea Pigs, Chinchillas", "Fiber": "32% Crude Fiber"},
        [("BLZ-THY-500G", "500g Pack", 500, 299), ("BLZ-THY-1KG", "1 kg Value Pack", 1000, 549)],
    ),
    (
        "versele-laga-crispy-muesli-hamsters",
        "Versele-Laga Crispy Muesli Complete Hamster & Gerbil Food",
        "versele-laga", "small-pets", "small-pet-food",
        "Energy-rich gourmet blend of puffed grains, crunchy vegetables, and nuts with Happy & Healthy pellets for Syrian and dwarf hamsters.",
        "/images/prod-bird-fish-food.jpg", ["Small Pet", "Imported"], False,
        {"Pets": "Hamsters, Gerbils, Mice", "Origin": "Belgium"},
        [("VSL-HAM-400G", "400g Pack", 400, 325), ("VSL-HAM-1KG", "1 kg Pack", 1000, 690)],
    ),
    (
        "chipsi-classic-wood-shavings-bedding",
        "Chipsi Classic Dust-Free Softwood Small Pet Bedding",
        "chipsi", "small-pets", "small-pet-care",
        "German-engineered kiln-dried spruce & fir shavings with high moisture absorption and natural odor binding for spotless small pet cages.",
        "/images/prod-cat-litter.jpg", ["Small Pet", "Odor Control", "Organic"], False,
        {"Material": "Dust-Free Softwood", "Origin": "Germany"},
        [("CHP-CLS-1KG", "1 kg Compressed Bale (15L)", 1000, 340), ("CHP-CLS-3.2KG", "3.2 kg Jumbo Bale (60L)", 3200, 890)],
    ),
    (
        "savic-rody-water-bottle-300ml",
        "Savic Biba No-Drip Small Pet Water Bottle (300 ml)",
        "savic", "small-pets", "small-pet-care",
        "BPA-free clear graduated drinking bottle with stainless-steel double-ball sipper spout and wire cage clip for rabbits and guinea pigs.",
        "/images/prod-toys-bed.jpg", ["Small Pet", "Accessories"], False,
        {"Capacity": "300 ml", "Spout": "Stainless Steel No-Drip"},
        [("SVC-BIB-300", "300 ml Bottle", 120, 345)],
    ),
]


def run_extension():
    rng = random.Random(42)
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            # Load pet_types
            cur.execute("SELECT slug, id FROM pet_types")
            pet_ids = dict(cur.fetchall())

            # Insert extra categories
            for pet_slug, name, slug, desc, img, order in EXTRA_CATEGORIES:
                cur.execute(
                    """
                    INSERT INTO categories (pet_type_id, name, slug, description, image_url, display_order)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (slug) DO NOTHING
                    """,
                    (pet_ids[pet_slug], name, slug, desc, img, order),
                )

            cur.execute("SELECT slug, id FROM categories")
            cat_ids = dict(cur.fetchall())

            # Insert extra brands
            for name, slug, _desc in EXTRA_BRANDS:
                cur.execute(
                    "INSERT INTO brands (name, slug) VALUES (%s, %s) ON CONFLICT (slug) DO NOTHING",
                    (name, slug),
                )
            cur.execute("SELECT slug, id FROM brands")
            brand_ids = dict(cur.fetchall())

            # Load shops
            cur.execute("SELECT id, slug FROM shops ORDER BY id")
            shops = cur.fetchall()

            added_products = 0
            added_variants = 0
            added_listings = 0

            for slug, name, brand_slug, pet_slug, cat_slug, desc, img, tags, featured, specs, variants in EXTENDED_PRODUCTS:
                cur.execute("SELECT id FROM master_products WHERE slug = %s", (slug,))
                row = cur.fetchone()
                if row:
                    continue

                cur.execute(
                    """
                    INSERT INTO master_products (name, slug, brand_id, pet_type_id, category_id, description, image_url, specifications_json, tags, is_featured, is_active)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, TRUE)
                    RETURNING id
                    """,
                    (
                        name, slug, brand_ids[brand_slug], pet_ids[pet_slug], cat_ids[cat_slug],
                        desc, img, json.dumps(specs), tags, featured,
                    ),
                )
                prod_id = cur.fetchone()[0]
                added_products += 1

                for sku, label, grams, mrp in variants:
                    cur.execute(
                        """
                        INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr, is_active)
                        VALUES (%s, %s, %s, %s, %s, TRUE)
                        RETURNING id
                        """,
                        (prod_id, sku, label, grams, mrp),
                    )
                    vid = cur.fetchone()[0]
                    added_variants += 1

                    # Let 2 to 4 Madurai shops list this variant at their own independent selling price!
                    num_shops = rng.choice([2, 3, 4])
                    chosen_shops = rng.sample(shops, k=min(num_shops, len(shops)))
                    for shop_id, _ in chosen_shops:
                        discount = rng.uniform(0.86, 0.98)
                        store_price = round(mrp * discount / 5) * 5
                        stock = rng.choice([3, 6, 10, 14, 22, 30])
                        cur.execute(
                            """
                            INSERT INTO shop_listings (shop_id, variant_id, price_inr, stock_qty, low_stock_threshold, is_active)
                            VALUES (%s, %s, %s, %s, 5, TRUE)
                            ON CONFLICT (shop_id, variant_id) DO NOTHING
                            """,
                            (shop_id, vid, store_price, stock),
                        )
                        added_listings += 1

            conn.commit()
            cur.execute("SELECT COUNT(*) FROM master_products")
            total_p = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM product_variants")
            total_v = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM shop_listings")
            total_l = cur.fetchone()[0]
            print(f"Extended catalog complete! Added +{added_products} products, +{added_variants} variants, +{added_listings} shop listings.")
            print(f"Totals in DB: {total_p} master products, {total_v} variants, {total_l} shop-priced listings.")


if __name__ == "__main__":
    run_extension()
