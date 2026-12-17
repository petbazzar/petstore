import os
import json
import random
import psycopg

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://pawbazaar:pawbazaar_dev_password@localhost:5432/pawbazaar",
)

ULTRA_BRANDS = [
    ("Farmina Vet Life", "farmina-vet-life"),
    ("Chappi", "chappi"),
    ("Purepet", "purepet"),
    ("SmartHeart", "smartheart"),
    ("Arden Grange", "arden-grange"),
    ("Taste of the Wild", "taste-of-the-wild"),
    ("Vetoquinol", "vetoquinol"),
    ("Skyec", "skyec"),
    ("Petcare", "petcare"),
    ("Frontline", "frontline"),
    ("Bayer", "bayer"),
    ("Skatrs", "skatrs"),
    ("Truelove", "truelove"),
    ("Flexi", "flexi"),
    ("Outward Hound", "outward-hound"),
    ("Matisse", "matisse"),
    ("Friskies", "friskies"),
    ("Pawpourri", "pawpourri"),
]

# (slug, name, brand_slug, pet_slug, cat_slug, desc, image_url, tags, is_featured, specs, variants)
ULTRA_PRODUCTS = [
    # ===================== VET PRESCRIPTION DIETS (14) =====================
    (
        "rc-vet-urinary-so-dog-dry",
        "Royal Canin Veterinary Diet Urinary S/O Adult Dog Dry Food",
        "royal-canin", "dogs", "dog-food",
        "Vet-prescribed therapeutic diet formulated to dissolve struvite stones, dilute urine, and help prevent urinary crystal recurrence in adult dogs.",
        "/images/prod-dog-dry-food.jpg", ["Vet Recommended", "Urinary Care", "Adult"], True,
        {"Diet Type": "Veterinary Prescription", "Condition": "Urinary / Struvite Stones"},
        [("RCV-USO-2KG", "2 kg Pack", 2000, 2600), ("RCV-USO-7.5KG", "7.5 kg Pack", 7500, 8400)],
    ),
    (
        "rc-vet-gastrointestinal-dog-dry",
        "Royal Canin Veterinary Diet Gastrointestinal Adult Dog Dry Food",
        "royal-canin", "dogs", "dog-food",
        "Highly digestible formula with balanced fibers, prebiotics, and EPA/DHA to soothe acute digestive upset, vomiting, and loose stools.",
        "/images/prod-dog-dry-food.jpg", ["Vet Recommended", "Sensitive Stomach", "Adult"], False,
        {"Diet Type": "Veterinary Prescription", "Condition": "GI & Digestive Support"},
        [("RCV-GID-2KG", "2 kg Pack", 2000, 2750), ("RCV-GID-7.5KG", "7.5 kg Pack", 7500, 8250)],
    ),
    (
        "rc-vet-gastrointestinal-lowfat-dog",
        "Royal Canin Veterinary Diet Gastrointestinal Low Fat Dog Dry Food",
        "royal-canin", "dogs", "dog-food",
        "Low-fat clinical diet tailored for dogs needing fat-restricted nutrition such as pancreatitis or hyperlipidemia.",
        "/images/prod-dog-dry-food.jpg", ["Vet Recommended", "Low Fat", "Sensitive Stomach"], False,
        {"Diet Type": "Veterinary Prescription", "Fat Level": "Low Fat"},
        [("RCV-GLF-1.5KG", "1.5 kg Pack", 1500, 1980), ("RCV-GLF-6KG", "6 kg Pack", 6000, 7200)],
    ),
    (
        "rc-vet-hypoallergenic-dog-dry",
        "Royal Canin Veterinary Diet Hypoallergenic Hydrolysed Dog Dry Food",
        "royal-canin", "dogs", "dog-food",
        "Hydrolysed low-molecular-weight soy protein diet engineered to eliminate adverse food allergies and skin irritation.",
        "/images/prod-dog-dry-food.jpg", ["Vet Recommended", "Hypoallergenic", "Skin & Coat"], False,
        {"Diet Type": "Veterinary Prescription", "Protein": "Hydrolysed Protein"},
        [("RCV-HYP-2KG", "2 kg Pack", 2000, 2950), ("RCV-HYP-7KG", "7 kg Pack", 7000, 8950)],
    ),
    (
        "rc-vet-recovery-canned-wet",
        "Royal Canin Veterinary Diet Recovery Soft Mousse Wet Food (Dogs & Cats)",
        "royal-canin", "dogs", "dog-food",
        "High-energy, ultra-soft syringe-feedable mousse designed for post-surgery, ICU, and convalescing dogs and cats.",
        "/images/prod-dog-wet-food.jpg", ["Vet Recommended", "Wet Food", "Recovery"], True,
        {"Texture": "Ultra-Soft Mousse", "Suitable For": "Dogs & Cats"},
        [("RCV-REC-195G", "Single 195g Can", 195, 360), ("RCV-REC-6", "Pack of 6 x 195g Cans", 1170, 2100)],
    ),
    (
        "rc-vet-satiety-weight-dog",
        "Royal Canin Veterinary Diet Satiety Weight Management Dog Dry Food",
        "royal-canin", "dogs", "dog-food",
        "High-fiber, high-protein clinical weight-loss formula that keeps dogs feeling full between meals while preserving lean muscle.",
        "/images/prod-dog-dry-food.jpg", ["Vet Recommended", "Weight Management"], False,
        {"Diet Type": "Veterinary Prescription", "Goal": "Safe Weight Loss"},
        [("RCV-SAT-1.5KG", "1.5 kg Pack", 1500, 2150), ("RCV-SAT-6KG", "6 kg Pack", 6000, 7650)],
    ),
    (
        "rc-vet-renal-chicken-cat-wet",
        "Royal Canin Veterinary Diet Renal Chicken Adult Cat Wet Pouches",
        "royal-canin", "cats", "cat-food",
        "Low-phosphorus, kidney-supporting aromatic chicken gravy pouches tailored to stimulate appetite in cats with chronic renal insufficiency.",
        "/images/prod-cat-wet-food.jpg", ["Vet Recommended", "Renal Care", "Wet Food"], False,
        {"Diet Type": "Veterinary Prescription", "Condition": "Kidney / Renal Care"},
        [("RCV-RNC-12", "Box of 12 x 85g Pouches", 1020, 2340)],
    ),
    (
        "rc-vet-gastrointestinal-cat-wet",
        "Royal Canin Veterinary Diet Gastrointestinal Adult Cat Wet Pouches",
        "royal-canin", "cats", "cat-food",
        "High-energy digestible feline wet pouches with prebiotics and electrolytes for sensitive cat stomachs.",
        "/images/prod-cat-wet-food.jpg", ["Vet Recommended", "Sensitive Stomach", "Wet Food"], False,
        {"Diet Type": "Veterinary Prescription", "Pack": "12 x 85g Pouches"},
        [("RCV-GIC-12", "Box of 12 x 85g Pouches", 1020, 2490)],
    ),
    (
        "farmina-vetlife-cardiac-dog",
        "Farmina Vet Life Cardiac Canine Formula Adult Dog Dry Food",
        "farmina-vet-life", "dogs", "dog-food",
        "Low-sodium Italian veterinary diet enriched with taurine, L-carnitine, and Omega-3 to support heart muscle function.",
        "/images/prod-dog-dry-food.jpg", ["Vet Recommended", "Heart Care", "Imported"], False,
        {"Condition": "Cardiac Support", "Origin": "Italy"},
        [("FVL-CRD-2KG", "2 kg Pack", 2000, 2420)],
    ),
    (
        "farmina-vetlife-hepatic-dog-wet",
        "Farmina Vet Life Hepatic Liver Support Dog Wet Food",
        "farmina-vet-life", "dogs", "dog-food",
        "Low-copper, high-antioxidant veterinary liver-care wet food designed to ease hepatic workload.",
        "/images/prod-dog-wet-food.jpg", ["Vet Recommended", "Liver Care", "Wet Food"], False,
        {"Condition": "Hepatic / Liver Care", "Format": "300g Cans"},
        [("FVL-HEP-300G", "Single 300g Can", 300, 390), ("FVL-HEP-6", "Pack of 6 x 300g Cans", 1800, 2280)],
    ),
    (
        "farmina-vetlife-gastro-cat-dry",
        "Farmina Vet Life Gastrointestinal Feline Formula Dry Cat Food",
        "farmina-vet-life", "cats", "cat-food",
        "Easily digestible Italian vet formula with MOS/FOS prebiotics to restore feline gut flora.",
        "/images/prod-cat-dry-food.jpg", ["Vet Recommended", "Sensitive Stomach", "Imported"], False,
        {"Condition": "Feline GI Care", "Origin": "Italy"},
        [("FVL-GIC-2KG", "2 kg Pack", 2000, 2590)],
    ),
    (
        "farmina-vetlife-struvite-cat-dry",
        "Farmina Vet Life Struvite Urinary Management Cat Dry Food",
        "farmina-vet-life", "cats", "cat-food",
        "Urine-acidifying clinical diet with controlled magnesium and DL-methionine to dissolve feline struvite crystals.",
        "/images/prod-cat-dry-food.jpg", ["Vet Recommended", "Urinary Care"], False,
        {"Condition": "Feline Struvite / Urinary"},
        [("FVL-STR-2KG", "2 kg Pack", 2000, 2450)],
    ),
    (
        "drools-vetpro-urinary-cat-dry",
        "Drools VET PRO Urinary Tract Care Adult Cat Dry Food",
        "drools", "cats", "cat-food",
        "Affordable Indian vet-formulated urinary support dry food with cranberry extract and balanced mineral levels.",
        "/images/prod-cat-dry-food.jpg", ["Vet Recommended", "Urinary Care", "Value Pack"], False,
        {"Condition": "Urinary Tract Health", "Origin": "India"},
        [("DVP-URC-1.2KG", "1.2 kg Pack", 1200, 599)],
    ),
    (
        "drools-vetpro-obesity-dog-dry",
        "Drools VET PRO Obesity & Weight Control Dog Dry Food",
        "drools", "dogs", "dog-food",
        "L-carnitine enriched low-calorie dry food helping overweight dogs burn fat safely while staying satisfied.",
        "/images/prod-dog-dry-food.jpg", ["Vet Recommended", "Weight Management"], False,
        {"Condition": "Weight Control", "Key Active": "L-Carnitine"},
        [("DVP-OBS-3KG", "3 kg Pack", 3000, 1450)],
    ),

    # ===================== EVERYDAY & BREED DOG FOOD (16) =====================
    (
        "rc-golden-retriever-adult-dry",
        "Royal Canin Golden Retriever Adult Dry Dog Food",
        "royal-canin", "dogs", "dog-food",
        "Tailor-made kibble for Golden Retrievers enriched with borage oil, EPA/DHA, and taurine for healthy heart and golden feathering.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Breed Specific", "Bestseller"], True,
        {"Breed": "Golden Retriever (15m+)", "Key Benefit": "Coat & Heart Health"},
        [("RC-GLD-3KG", "3 kg Pack", 3000, 3150), ("RC-GLD-12KG", "12 kg Pack", 12000, 10400)],
    ),
    (
        "rc-shih-tzu-adult-dry",
        "Royal Canin Shih Tzu Adult Dry Dog Food",
        "royal-canin", "dogs", "dog-food",
        "Crescent-shaped kibble engineered for brachycephalic jaws, enriched with omega fatty acids for long flowing coats and reduced stool odor.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Breed Specific", "Small Breed"], True,
        {"Breed": "Shih Tzu (10m+)", "Key Benefit": "Long Coat & Easy Pick-Up"},
        [("RC-SHZ-1.5KG", "1.5 kg Pack", 1500, 1780), ("RC-SHZ-7.5KG", "7.5 kg Pack", 7500, 7650)],
    ),
    (
        "rc-pug-adult-dry",
        "Royal Canin Pug Adult Dry Dog Food",
        "royal-canin", "dogs", "dog-food",
        "Cloverleaf kibble tailored for Pug flat muzzles with skin-fold barrier nutrients and ideal weight support.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Breed Specific", "Small Breed"], False,
        {"Breed": "Pug (10m+)", "Key Benefit": "Skin Barrier & Ideal Weight"},
        [("RC-PUG-1.5KG", "1.5 kg Pack", 1500, 1760), ("RC-PUG-3KG", "3 kg Pack", 3000, 3290)],
    ),
    (
        "rc-beagle-adult-dry",
        "Royal Canin Beagle Adult Dry Dog Food",
        "royal-canin", "dogs", "dog-food",
        "X-shaped kibble slows rapid eating in Beagles while supporting joint cartilage and lean body condition.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Breed Specific", "Weight Management"], False,
        {"Breed": "Beagle (12m+)", "Kibble": "Slow-Eat X-Shape"},
        [("RC-BGL-3KG", "3 kg Pack", 3000, 3150)],
    ),
    (
        "rc-maxi-starter-mother-babydog",
        "Royal Canin Maxi Starter Mother & Babydog Dry Food",
        "royal-canin", "dogs", "dog-food",
        "High-energy weaning formula that rehydrates into porridge for pregnant/lactating large-breed mothers and puppies up to 2 months.",
        "/images/prod-dog-dry-food.jpg", ["Puppy", "Large Breed", "Bestseller"], False,
        {"Life Stage": "Mother & Weaning Puppy (<2m)", "Breed Size": "Large (26-44 kg)"},
        [("RC-MXS-4KG", "4 kg Pack", 4000, 3650), ("RC-MXS-15KG", "15 kg Pack", 15000, 11400)],
    ),
    (
        "pedigree-pro-puppy-large-breed",
        "Pedigree PRO Expert Nutrition Puppy Large Breed Dry Food",
        "pedigree", "dogs", "dog-food",
        "Colostrum, glucosamine, and balanced calcium-to-phosphorus ratio supporting controlled bone growth in large-breed puppies.",
        "/images/prod-dog-dry-food.jpg", ["Puppy", "Large Breed"], False,
        {"Life Stage": "Puppy (3-18m)", "Key Actives": "Colostrum & Glucosamine"},
        [("PPR-PLB-3KG", "3 kg Pack", 3000, 1290), ("PPR-PLB-10KG", "10 kg Pack", 10000, 3950)],
    ),
    (
        "pedigree-pro-senior-dog-dry",
        "Pedigree PRO Expert Nutrition Senior Dog (7+ Years) Dry Food",
        "pedigree", "dogs", "dog-food",
        "Easy-to-digest senior formula with Vitamin E antioxidants, prebiotics, and joint-care glucosamine for older dogs.",
        "/images/prod-dog-dry-food.jpg", ["Senior", "Joint Care"], False,
        {"Life Stage": "Senior (7+ Years)"},
        [("PPR-SNR-3KG", "3 kg Pack", 3000, 1260)],
    ),
    (
        "chappi-adult-chicken-rice-dry",
        "Chappi Adult Complete Dry Dog Food — Chicken & Rice",
        "chappi", "dogs", "dog-food",
        "Budget-friendly, easily digestible low-fat chicken & rice meal widely trusted across Indian homes and community dog feeders.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Value Pack", "Bestseller"], False,
        {"Flavor": "Chicken & Rice", "Benefit": "Gentle Low-Fat Digestion"},
        [("CHP-CR-3KG", "3 kg Pack", 3000, 620), ("CHP-CR-10KG", "10 kg Pack", 10000, 1850), ("CHP-CR-20KG", "20 kg Pack", 20000, 3450)],
    ),
    (
        "purepet-chicken-veg-adult-dry",
        "Purepet Chicken & Vegetable Everyday Adult Dry Dog Food",
        "purepet", "dogs", "dog-food",
        "Economical daily balanced nutrition with chicken, vegetables, vitamins, and minerals for adult dogs of all breeds.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Value Pack"], False,
        {"Flavor": "Chicken & Vegetables", "Origin": "India"},
        [("PRP-CV-3KG", "3 kg Pack", 3000, 499), ("PRP-CV-10KG", "10 kg Pack", 10000, 1399), ("PRP-CV-20KG", "20 kg Pack", 20000, 2499)],
    ),
    (
        "smartheart-power-pack-puppy",
        "SmartHeart Power Pack High-Energy Puppy Dry Dog Food",
        "smartheart", "dogs", "dog-food",
        "High-protein, high-calorie muscle-building formula for active medium and large breed puppies.",
        "/images/prod-dog-dry-food.jpg", ["Puppy", "High Protein"], False,
        {"Life Stage": "Active Puppy", "Origin": "Thailand"},
        [("SMH-PPP-3KG", "3 kg Pack", 3000, 1180), ("SMH-PPP-10KG", "10 kg Pack", 10000, 3490)],
    ),
    (
        "arden-grange-adult-chicken-rice",
        "Arden Grange Adult Fresh Chicken & Rice Hypoallergenic Dog Food",
        "arden-grange", "dogs", "dog-food",
        "UK-made naturally hypoallergenic recipe free from wheat gluten, beef, soy, and dairy with added krill and glucosamine.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Hypoallergenic", "Imported"], False,
        {"Origin": "United Kingdom", "Free From": "Wheat, Soy, Dairy, Beef"},
        [("ARG-AC-2KG", "2 kg Pack", 2000, 1890), ("ARG-AC-12KG", "12 kg Pack", 12000, 7950)],
    ),
    (
        "taste-of-the-wild-high-prairie",
        "Taste of the Wild High Prairie Roasted Bison & Venison Grain-Free",
        "taste-of-the-wild", "dogs", "dog-food",
        "USA-crafted grain-free protein blend featuring roasted bison, venison, sweet potatoes, and species-specific probiotics.",
        "/images/prod-dog-dry-food.jpg", ["Grain-Free", "High Protein", "Imported"], True,
        {"Origin": "USA", "Protein": "32% Roasted Bison & Venison"},
        [("TOW-HP-2KG", "2 kg Pack", 2000, 2350), ("TOW-HP-12.2KG", "12.2 kg Pack", 12200, 10200)],
    ),
    (
        "farmina-nd-quinoa-skin-coat-duck",
        "Farmina N&D Quinoa Skin & Coat Duck, Coconut & Turmeric Adult",
        "farmina-nd", "dogs", "dog-food",
        "Single-animal-protein grain-free functional diet with quinoa and coconut oil for dogs prone to itching and seasonal allergies.",
        "/images/prod-dog-dry-food.jpg", ["Grain-Free", "Skin & Coat", "Hypoallergenic"], False,
        {"Protein": "Single-Source Duck", "Origin": "Italy"},
        [("FRM-QSC-2.5KG", "2.5 kg Pack", 2500, 3290)],
    ),
    (
        "drools-focus-starter-super-premium",
        "Drools Focus Starter Super Premium Weaning Puppy Dry Food",
        "drools", "dogs", "dog-food",
        "Real chicken #1 ingredient weaning diet with DHA for brain development and gentle prebiotics for 3-week to 3-month puppies.",
        "/images/prod-dog-dry-food.jpg", ["Puppy", "High Protein", "Bestseller"], False,
        {"Life Stage": "Starter / Weaning Puppy", "Main Ingredient": "Real Chicken"},
        [("DRL-FST-1.2KG", "1.2 kg Pack", 1200, 560), ("DRL-FST-4KG", "4 kg Pack", 4000, 1690)],
    ),
    (
        "orijen-puppy-large-grain-free",
        "Orijen Biologically Appropriate Puppy Large Grain-Free Dry Food",
        "orijen", "dogs", "dog-food",
        "85% free-run poultry, wild-caught fish, and cage-free eggs with controlled mineral levels for large-breed puppy joint development.",
        "/images/prod-dog-dry-food.jpg", ["Puppy", "Large Breed", "Grain-Free", "Imported"], False,
        {"Origin": "Canada", "Animal Ingredients": "85%"},
        [("ORJ-PL-2KG", "2 kg Pack", 2000, 3290), ("ORJ-PL-11.4KG", "11.4 kg Pack", 11400, 12990)],
    ),
    (
        "acana-wild-coast-fish-dog",
        "Acana Classics Wild Coast Sustainable Fish & Oats Dog Food",
        "acana", "dogs", "dog-food",
        "Loaded with wild-caught Pacific herring, flounder, and silver hake plus low-glycemic steel-cut oats for radiant skin & coat.",
        "/images/prod-dog-dry-food.jpg", ["Skin & Coat", "High Protein", "Imported"], False,
        {"Origin": "Canada", "Protein Source": "Wild-Caught Fish"},
        [("ACN-WC-2KG", "2 kg Pack", 2000, 2390), ("ACN-WC-11.4KG", "11.4 kg Pack", 11400, 9650)],
    ),

    # ===================== PHARMACY, SUPPLEMENTS & TICK CARE (14) =====================
    (
        "virbac-ostopet-calcium-syrup",
        "Virbac Ostopet Calcium, Phosphorus & Vitamin D3 Syrup (Dogs & Cats)",
        "virbac", "dogs", "health-supplements",
        "Vet-trusted palatable liquid calcium supplement supporting strong bones, teething puppies, nursing mothers, and senior mobility.",
        "/images/prod-supplements.jpg", ["Vet Recommended", "Calcium Rich", "Puppy", "Bestseller"], True,
        {"Suitable For": "Dogs & Cats", "Key Actives": "Calcium, Phosphorus, Vit D3 & B12"},
        [("VRB-OST-150ML", "150 ml Bottle", 150, 149), ("VRB-OST-500ML", "500 ml Bottle", 500, 395)],
    ),
    (
        "virbac-nutrich-multivitamin-tabs",
        "Virbac Nutrich Daily Multivitamin & Mineral Chewable Tablets",
        "virbac", "dogs", "health-supplements",
        "Complete daily multivitamin tablet pack strengthening immunity, appetite, and coat vitality in dogs and cats.",
        "/images/prod-supplements.jpg", ["Vet Recommended", "Immunity"], False,
        {"Count": "60 Chewable Tablets", "Suitable For": "Dogs & Cats"},
        [("VRB-NTR-60", "60 Tablets Bottle", 90, 260)],
    ),
    (
        "virbac-epiotic-ear-cleanser",
        "Virbac Epiotic Salicylic Acid Non-Irritating Pet Ear Cleanser",
        "virbac", "dogs", "grooming-bath",
        "Alcohol-free veterinary ear wash that gently dissolves ear wax, removes odor, and helps prevent ear infections in floppy-eared breeds.",
        "/images/prod-grooming-shampoo.jpg", ["Vet Recommended", "Grooming", "Bestseller"], True,
        {"Key Benefit": "Wax Removal & Odor Control", "Suitable For": "Dogs & Cats"},
        [("VRB-EPI-100ML", "100 ml Bottle", 120, 385)],
    ),
    (
        "virbac-clinar-m-antifungal-shampoo",
        "Virbac Clinar M Miconazole & Chlorhexidine Medicated Pet Shampoo",
        "virbac", "dogs", "grooming-bath",
        "Antibacterial and antifungal medicated shampoo prescribed for skin infections, hot spots, dandruff, and fungal dermatitis.",
        "/images/prod-grooming-shampoo.jpg", ["Vet Recommended", "Sensitive Skin"], False,
        {"Actives": "Miconazole 2% + Chlorhexidine 2%"},
        [("VRB-CLM-200ML", "200 ml Bottle", 220, 415)],
    ),
    (
        "vetoquinol-merical-pet-briskit-calcium",
        "Vetoquinol Merical Pet Briskit DS High-Strength Calcium Tablets",
        "vetoquinol", "dogs", "health-supplements",
        "Double-strength flavored calcium tablets enriched with Vitamin D3 and B12 for rapid skeletal growth in large-breed puppies.",
        "/images/prod-supplements.jpg", ["Vet Recommended", "Calcium Rich", "Large Breed"], False,
        {"Count": "40 Chewable Tablets", "Brand": "Vetoquinol"},
        [("VTQ-MRC-40", "40 Tablets Jar", 140, 375)],
    ),
    (
        "skyec-skycal-calcium-syrup",
        "Skyec SkyCal Palatable Calcium & Vitamin Syrup for Pets",
        "skyec", "dogs", "health-supplements",
        "Easy-to-dose liquid calcium and phosphorus tonic promoting bone density and healthy teeth.",
        "/images/prod-supplements.jpg", ["Calcium Rich", "Puppy", "Value Pack"], False,
        {"Format": "Liquid Syrup", "Suitable For": "Puppies, Adult Dogs & Cats"},
        [("SKY-CAL-200ML", "200 ml Bottle", 220, 189)],
    ),
    (
        "petcare-petjoint-glucosamine-tabs",
        "Petcare Pet Joint Glucosamine & Chondroitin Arthritis Tablets",
        "petcare", "dogs", "health-supplements",
        "Vet-recommended hip & joint tablets with glucosamine, chondroitin, and manganese to ease stiffness and support senior mobility.",
        "/images/prod-supplements.jpg", ["Vet Recommended", "Joint Care", "Senior", "Bestseller"], True,
        {"Key Actives": "Glucosamine + Chondroitin", "Suitable For": "Senior & Large Breeds"},
        [("PTC-JNT-12", "1 Strip (12 Tablets)", 40, 260), ("PTC-JNT-24", "2 Strips (24 Tablets)", 80, 495)],
    ),
    (
        "petcare-nutricoat-advance-omega",
        "Petcare Nutricoat Advance Omega 3 & 6 Coat Shine Syrup",
        "petcare", "dogs", "health-supplements",
        "Concentrated essential fatty acid and zinc tonic that controls heavy hair fall and heals flaky skin.",
        "/images/prod-supplements.jpg", ["Skin & Coat", "Vet Recommended"], False,
        {"Volume": "400 ml", "Benefit": "Anti-Hairfall & Coat Shine"},
        [("PTC-NTC-400ML", "400 ml Bottle", 430, 470)],
    ),
    (
        "himalaya-liv52-pet-liver-tonic",
        "Himalaya Liv.52 Pet Herbal Liver Protection & Appetite Syrup",
        "himalaya", "dogs", "health-supplements",
        "India's #1 herbal veterinary liver tonic that stimulates appetite, protects liver cells, and aids recovery after medication.",
        "/images/prod-supplements.jpg", ["Vet Recommended", "Organic", "Bestseller"], True,
        {"Key Benefit": "Liver Care & Appetite Booster", "Suitable For": "Dogs & Cats"},
        [("HIM-L52-200ML", "200 ml Bottle", 230, 195)],
    ),
    (
        "himalaya-digyton-plus-digestion",
        "Himalaya Digyton Plus Herbal Digestion & Tummy Relief Syrup",
        "himalaya", "dogs", "health-supplements",
        "Natural digestive enzyme syrup with cardamom and black pepper to relieve gas, colic, and indigestion in puppies and adult dogs.",
        "/images/prod-supplements.jpg", ["Sensitive Stomach", "Organic", "Puppy"], False,
        {"Benefit": "Relieves Gas & Improves Digestion"},
        [("HIM-DGT-100ML", "100 ml Bottle", 130, 165)],
    ),
    (
        "himalaya-himpyrin-anti-inflammatory",
        "Himalaya Himpyrin Herbal Anti-Inflammatory & Pain Relief Drops",
        "himalaya", "dogs", "health-supplements",
        "Gentle plant-based drops formulated to ease fever, joint soreness, and post-injury inflammation in dogs and cats.",
        "/images/prod-supplements.jpg", ["Vet Recommended", "Organic"], False,
        {"Format": "30 ml Dropper Bottle"},
        [("HIM-HMP-30ML", "30 ml Dropper Bottle", 55, 155)],
    ),
    (
        "himalaya-scavon-vet-wound-spray",
        "Himalaya Scavon Vet Herbal Antiseptic Wound Healing Spray",
        "himalaya", "dogs", "health-supplements",
        "Neem & eucalyptus antibacterial spray for quick healing of minor cuts, paw abrasions, and maggot-repelling wound protection.",
        "/images/prod-supplements.jpg", ["Organic", "First Aid"], False,
        {"Format": "100 ml Aerosol Spray"},
        [("HIM-SCV-100ML", "100 ml Spray", 140, 210)],
    ),
    (
        "frontline-plus-tick-flea-spoton",
        "Frontline Plus Anti-Tick & Flea Spot-On Pipette for Dogs",
        "frontline", "dogs", "grooming-bath",
        "Fast-acting waterproof fipronil spot-on that kills adult ticks, fleas, and flea eggs for 30 full days with one easy neck application.",
        "/images/prod-supplements.jpg", ["Tick & Flea", "Vet Recommended", "Bestseller"], True,
        {"Protection": "30 Days Waterproof", "Active": "Fipronil + (S)-Methoprene"},
        [("FRL-S-10", "Small Dogs (2-10 kg)", 30, 395), ("FRL-M-20", "Medium Dogs (10-20 kg)", 35, 455), ("FRL-L-40", "Large Dogs (20-40 kg)", 40, 520)],
    ),
    (
        "bayer-kiltix-tick-collar-large",
        "Bayer Kiltix Long-Lasting Anti-Tick & Flea Collar for Dogs",
        "bayer", "dogs", "grooming-bath",
        "German veterinary tick collar delivering up to 6 months of continuous protection against brown dog ticks and fleas.",
        "/images/prod-harness-leash.jpg", ["Tick & Flea", "Vet Recommended"], False,
        {"Duration": "Up to 6 Months", "Brand": "Bayer / Elanco"},
        [("BYR-KLT-M", "Medium (53 cm)", 70, 995), ("BYR-KLT-L", "Large (70 cm)", 90, 1195)],
    ),

    # ===================== BEDS, CRATES, WALK GEAR & HYGIENE (16) =====================
    (
        "skatrs-square-washable-cushion-bed",
        "Skatrs Soft Bolster Square Washable Cushion Dog Bed",
        "skatrs", "dogs", "beds-toys",
        "Plush microfiber-filled bolster bed with removable machine-washable zippered cover and anti-skid bottom for cool tile floors.",
        "/images/prod-toys-bed.jpg", ["Washable", "Bestseller", "Adult"], True,
        {"Cover": "Removable & Machine Washable", "Base": "Anti-Skid"},
        [("SKT-SQ-M", "Medium (70 x 55 cm)", 1400, 999), ("SKT-SQ-L", "Large (90 x 70 cm)", 2100, 1599)],
    ),
    (
        "skatrs-round-calming-donut-bed",
        "Skatrs Ultra-Plush Round Calming Donut Bed for Dogs & Cats",
        "skatrs", "dogs", "beds-toys",
        "Raised donut rim provides cozy head & neck support for dogs and cats that love to curl up safely.",
        "/images/prod-toys-bed.jpg", ["Calming", "Puppy", "Small Breed"], False,
        {"Shape": "Round Donut Nest", "Suitable For": "Small Dogs & Cats"},
        [("SKT-DN-60", "60 cm Donut Bed", 950, 749)],
    ),
    (
        "pawpourri-orthopedic-memory-foam-bed",
        "Pawpourri Orthopedic Memory Foam Bolster Bed for Large & Senior Dogs",
        "pawpourri", "dogs", "beds-toys",
        "High-density orthopedic memory foam relieves pressure on arthritic hips and elbows with a breathable cotton-canvas removable cover.",
        "/images/prod-toys-bed.jpg", ["Senior", "Large Breed", "Joint Care"], True,
        {"Core": "High-Density Memory Foam", "Washable Cover": "Yes"},
        [("PWP-ORT-L", "Large (100 x 75 cm)", 3200, 2999), ("PWP-ORT-XL", "XL (120 x 90 cm)", 4100, 3899)],
    ),
    (
        "truelove-padded-reflective-collar",
        "Truelove Soft Mesh Padded 3M Reflective Dog Collar",
        "truelove", "dogs", "walk-gear",
        "Breathable neoprene-padded nylon collar with 3M reflective stitching and heavy-duty aluminum D-ring for safe night walks.",
        "/images/prod-harness-leash.jpg", ["Walk Gear", "Outdoor", "Bestseller"], True,
        {"Reflective": "3M High-Visibility", "Padding": "Soft Breathable Mesh"},
        [("TRL-CLR-S", "Small (30-35 cm)", 90, 760), ("TRL-CLR-M", "Medium (35-40 cm)", 120, 895), ("TRL-CLR-L", "Large (45-55 cm)", 150, 945)],
    ),
    (
        "truelove-front-clip-no-pull-harness",
        "Truelove Front-Clip No-Pull Ergonomic Reflective Dog Harness",
        "truelove", "dogs", "walk-gear",
        "Dual-clip (chest & back) escape-resistant mesh harness with top grab handle that stops leash pulling without choking the neck.",
        "/images/prod-harness-leash.jpg", ["Walk Gear", "Bestseller", "Adult"], True,
        {"Style": "No-Pull Front + Back Clip", "Handle": "Padded Traffic Control"},
        [("TRL-HRN-M", "Medium (56-69 cm Chest)", 260, 1495), ("TRL-HRN-L", "Large (69-81 cm Chest)", 320, 1695)],
    ),
    (
        "truelove-shock-absorbing-bungee-leash",
        "Truelove Heavy-Duty Shock-Absorbing Bungee Traffic Leash",
        "truelove", "dogs", "walk-gear",
        "Reflective braided nylon leash with stretch bungee core and padded traffic handle to absorb sudden lunges from strong breeds.",
        "/images/prod-harness-leash.jpg", ["Walk Gear", "Large Breed"], False,
        {"Length": "1.5m - 2.0m Stretch", "Clasp": "Aviation Aluminum"},
        [("TRL-LSH-L", "Large Reflective Leash", 240, 1095)],
    ),
    (
        "flexi-new-classic-retractable-leash",
        "Flexi New Classic 5m Retractable Tape Dog Leash (Made in Germany)",
        "flexi", "dogs", "walk-gear",
        "Smooth one-thumb brake and lock system giving your dog 5 meters of safe park exploration with German spring durability.",
        "/images/prod-harness-leash.jpg", ["Walk Gear", "Imported", "Bestseller"], False,
        {"Origin": "Germany", "Length": "5 Meters"},
        [("FLX-S-5M", "Small (Up to 15 kg)", 240, 1295), ("FLX-M-5M", "Medium (Up to 25 kg)", 310, 1695)],
    ),
    (
        "huft-biodegradable-poop-bags-dispenser",
        "HUFT Eco Biodegradable Poop Bags (8 Rolls / 120 Bags) + Bone Dispenser",
        "huft", "dogs", "walk-gear",
        "Extra-thick leak-proof lavender-scented eco poop bags with clip-on leash dispenser for clean neighborhood walks.",
        "/images/prod-harness-leash.jpg", ["Organic", "Walk Gear", "Value Pack"], False,
        {"Count": "120 Bags (8 Rolls) + Dispenser", "Material": "EPI Biodegradable"},
        [("HUFT-POOP-120", "120 Bags + Dispenser", 310, 399)],
    ),
    (
        "huft-puppy-pee-training-pads",
        "HUFT Ultra-Absorbent Activated Charcoal Puppy Pee Training Pads",
        "huft", "dogs", "grooming-bath",
        "5-layer leak-proof potty training pads with built-in pheromone attractant and odor-locking charcoal core for apartments.",
        "/images/prod-grooming-shampoo.jpg", ["Puppy", "Odor Control", "Bestseller"], True,
        {"Size": "60 x 60 cm", "Core": "Activated Charcoal 5-Layer"},
        [("HUFT-PAD-30", "Pack of 30 Pads", 1100, 599), ("HUFT-PAD-60", "Value Pack of 60 Pads", 2200, 1099)],
    ),
    (
        "huft-quick-dry-microfiber-towel",
        "HUFT Super-Absorbent Microfiber Quick-Dry Pet Bath Towel",
        "huft", "dogs", "grooming-bath",
        "Plush waffle-weave microfiber towel with dual hand pockets that absorbs 7x its weight in water after baths or monsoon walks.",
        "/images/prod-grooming-shampoo.jpg", ["Grooming", "Washable"], False,
        {"Size": "100 x 60 cm", "Material": "400 GSM Microfiber"},
        [("HUFT-TWL-L", "Large Bath Towel (100x60 cm)", 320, 499)],
    ),
    (
        "huft-soft-breathable-mesh-muzzle",
        "HUFT Soft Breathable Air-Mesh Adjustable Dog Muzzle",
        "huft", "dogs", "walk-gear",
        "Humane open-front mesh muzzle allowing dogs to pant and drink water during vet visits, grooming, or crowded travel.",
        "/images/prod-harness-leash.jpg", ["Walk Gear", "Grooming"], False,
        {"Material": "Breathable 3D Air Mesh", "Pant-Friendly": "Yes"},
        [("HUFT-MZL-M", "Medium Snout (18-22 cm)", 75, 449), ("HUFT-MZL-L", "Large Snout (22-26 cm)", 90, 499)],
    ),
    (
        "pets-empire-folding-wire-crate",
        "Pets Empire Double-Door Folding Metal Wire Dog Crate with Tray",
        "pets-empire", "dogs", "beds-toys",
        "Rust-resistant powder-coated steel kennel crate with slide-out leak-proof ABS tray and fold-flat carry handle for home training.",
        "/images/prod-toys-bed.jpg", ["Puppy", "Adult", "Training"], False,
        {"Doors": "2 (Front + Side)", "Tray": "Removable Slide-Out"},
        [("PTE-CRT-30", "30\" Medium Crate", 6500, 2999), ("PTE-CRT-36", "36\" Large Crate", 8500, 3999)],
    ),
    (
        "savic-trotter-travel-carrier",
        "Savic Trotter IATA-Style Hard Plastic Pet Travel Carrier (Cats & Small Dogs)",
        "savic", "dogs", "walk-gear",
        "Ventilated European hard-shell carrier with coated metal front door and top carry handle for safe vet visits and train/car trips.",
        "/images/prod-toys-bed.jpg", ["Small Breed", "Imported", "Outdoor"], False,
        {"Max Pet Weight": "Up to 7 kg", "Origin": "Belgium"},
        [("SVC-TRT-2", "Trotter 2 (56 x 37 x 33 cm)", 1650, 2295)],
    ),
    (
        "pets-empire-waterproof-car-seat-cover",
        "Pets Empire Waterproof Quilted Hammock Car Back-Seat Cover",
        "pets-empire", "dogs", "walk-gear",
        "Scratch-proof 600D Oxford hammock seat protector with seat-belt slits and non-slip backing for mud-free road trips.",
        "/images/prod-toys-bed.jpg", ["Outdoor", "Washable"], False,
        {"Material": "Waterproof 600D Oxford", "Fit": "Universal Cars & SUVs"},
        [("PTE-CSC-STD", "Universal Back-Seat Cover", 1250, 1299)],
    ),
    (
        "foodie-puppies-portable-water-bottle",
        "Foodie Puppies Leak-Proof One-Hand Travel Dog Water Dispenser Bottle",
        "foodie-puppies", "dogs", "walk-gear",
        "Press-to-fill trough bottle with silicone lock seal so unused water flows right back inside — essential for sunny Madurai walks.",
        "/images/prod-harness-leash.jpg", ["Outdoor", "Walk Gear", "Bestseller"], False,
        {"Capacity": "550 ml", "Material": "BPA-Free Food-Grade ABS"},
        [("FP-WBT-550", "550 ml Travel Bottle", 210, 449)],
    ),
    (
        "huft-paw-butter-balm-shea",
        "HUFT Natural Shea & Calendula Soothing Paw & Nose Butter Balm",
        "huft", "dogs", "grooming-bath",
        "100% lick-safe natural balm made with shea butter, coconut oil, and beeswax to heal cracked paw pads from hot pavements.",
        "/images/prod-grooming-shampoo.jpg", ["Organic", "Grooming", "Sensitive Skin"], False,
        {"Key Ingredients": "Shea Butter, Coconut Oil, Calendula", "Lick-Safe": "100%"},
        [("HUFT-PWB-50G", "50g Tin", 80, 349)],
    ),

    # ===================== MORE DOG TREATS, BONES & PUZZLE TOYS (12) =====================
    (
        "dogsee-chew-coconut-mini-pops",
        "Dogsee Chew Crunchy Himalayan Cheese & Coconut Mini Pops",
        "dogsee-chew", "dogs", "dog-treats",
        "Bite-sized puffed yak cheese bites infused with natural coconut for shiny coat and guilt-free training rewards.",
        "/images/prod-dog-treats.jpg", ["Organic", "Grain-Free", "Training Treats"], False,
        {"Flavor": "Cheese & Coconut", "Diet": "100% Vegetarian"},
        [("DGS-COC-70G", "70g Pouch", 70, 215)],
    ),
    (
        "huft-saras-lamb-lung-chews",
        "HUFT Sara's Single-Ingredient Dehydrated Lamb Lung Chews",
        "huft", "dogs", "dog-treats",
        "Light, airy, iron-rich dehydrated lamb lung pieces — hypoallergenic single-protein alternative for dogs sensitive to chicken.",
        "/images/prod-dog-treats.jpg", ["Hypoallergenic", "Grain-Free", "High Protein"], False,
        {"Ingredient": "100% Dehydrated Lamb Lung"},
        [("HUFT-LMB-70G", "70g Pouch", 70, 329)],
    ),
    (
        "chip-chops-chicken-codfish-sushi",
        "Chip Chops Real Chicken & Codfish Sushi Roll Dog Treats",
        "chip-chops", "dogs", "dog-treats",
        "Omega-3 rich codfish skin wrapped inside savory chicken rolls — soft, aromatic, and easy to tear into reward bites.",
        "/images/prod-dog-treats.jpg", ["High Protein", "Skin & Coat"], False,
        {"Flavor": "Chicken & Codfish Sushi"},
        [("CHP-SSH-70G", "70g Pouch", 70, 210)],
    ),
    (
        "jerhigh-milky-chicken-sticks",
        "JerHigh Milky & Real Chicken Calcium Soft Dog Sticks",
        "jerhigh", "dogs", "dog-treats",
        "Creamy milk-infused real chicken meat sticks loved by picky small breeds and growing puppies.",
        "/images/prod-dog-treats.jpg", ["Puppy", "Calcium Rich", "Training Treats"], False,
        {"Flavor": "Milk & Chicken", "Texture": "Soft Chew Sticks"},
        [("JRH-MLK-70G", "70g Pouch", 70, 185)],
    ),
    (
        "gnawlers-pressed-knot-chew-bones",
        "Gnawlers Pressed Rawhide Natural Knotted Chew Bones (Pack of 3)",
        "gnawlers", "dogs", "dog-treats",
        "Dense, long-lasting knotted chew bones that keep medium and large chewers busy while scraping away stubborn tartar.",
        "/images/prod-dog-treats.jpg", ["Heavy Chewer", "Dental Care", "Long Lasting"], False,
        {"Format": "Pressed Knotted Bones", "Pack": "3 Bones (6 inch)"},
        [("GNW-KNT-3", "Pack of 3 Bones (300g)", 300, 349)],
    ),
    (
        "meat-up-munchy-twists-chicken",
        "Meat Up Chicken Flavored Twisted Munchy Chew Sticks",
        "meat-up", "dogs", "dog-treats",
        "Value jar of chicken-flavored twisted chew sticks to satisfy daily gnawing urges for all breeds.",
        "/images/prod-dog-treats.jpg", ["Chew Sticks", "Value Pack"], False,
        {"Flavor": "Chicken", "Format": "Twisted Sticks"},
        [("MTU-TWT-400G", "400g Pack", 400, 199)],
    ),
    (
        "kong-extreme-black-heavy-chewer",
        "KONG Extreme Ultra-Durable Black Natural Rubber Dog Toy",
        "kong", "dogs", "beds-toys",
        "World's toughest black rubber KONG formula engineered specifically for power chewers like Rottweilers, Pitbulls, and German Shepherds.",
        "/images/prod-toys-bed.jpg", ["Heavy Chewer", "Enrichment", "Bestseller"], True,
        {"Rubber Grade": "KONG Extreme Black", "Stuffable": "Yes (Peanut Butter / Treats)"},
        [("KNG-EXT-M", "Medium (7-16 kg)", 180, 1095), ("KNG-EXT-L", "Large (13-30 kg)", 280, 1395)],
    ),
    (
        "chuckit-kick-fetch-soccer-ball",
        "Chuckit! Kick Fetch Grooved Canvas & Rubber Soccer Ball",
        "chuckit", "dogs", "beds-toys",
        "Deep curved grooves let your dog easily grab and carry this puncture-resistant soccer ball during high-energy outdoor play.",
        "/images/prod-toys-bed.jpg", ["Fetch Toy", "Outdoor", "Large Breed"], False,
        {"Diameter": "8 Inches (Large)", "Material": "Canvas, Rubber & Foam"},
        [("CHK-KFT-L", "Large 8\" Kick Fetch Ball", 380, 1699)],
    ),
    (
        "trixie-flip-board-strategy-puzzle",
        "Trixie Dog Activity Flip Board Level-2 Interactive Strategy Puzzle",
        "trixie", "dogs", "beds-toys",
        "German-engineered sliding, flipping, and cone-lifting brain puzzle game that reduces separation anxiety and sharpens intelligence.",
        "/images/prod-toys-bed.jpg", ["Enrichment", "Interactive", "Bestseller"], True,
        {"Difficulty": "Level 2 (Intermediate)", "Diameter": "23 cm"},
        [("TRX-FLP-23", "23 cm Strategy Board", 540, 1195)],
    ),
    (
        "outward-hound-hide-a-squirrel",
        "Outward Hound Hide-A-Squirrel Plush Interactive Puzzle Dog Toy",
        "outward-hound", "dogs", "beds-toys",
        "Stuff the 3 squeaky plush squirrels inside the soft tree trunk and watch your dog joyfully hunt and pull them out again and again.",
        "/images/prod-toys-bed.jpg", ["Plush Toy", "Enrichment", "Squeaky"], True,
        {"Includes": "1 Plush Trunk + 3 Squeaky Squirrels"},
        [("OWH-SQR-M", "Medium Tree + 3 Squirrels", 290, 1399)],
    ),
    (
        "fofos-silicone-calming-lick-mat",
        "Fofos Suction-Cup Silicone Calming Lick Mat for Dogs & Cats",
        "fofos", "dogs", "beds-toys",
        "Spread curd, peanut butter, or wet food onto the textured food-grade silicone mat and stick it to bathroom tiles for stress-free baths and nail trims.",
        "/images/prod-toys-bed.jpg", ["Calming", "Slow Feeder", "Grooming"], False,
        {"Material": "BPA-Free Food-Grade Silicone", "Suction Cups": "Yes"},
        [("FFS-LCK-1", "Textured Suction Lick Mat", 180, 449)],
    ),
    (
        "gigwi-squeaky-tennis-balls-pack3",
        "GiGwi Non-Abrasive Squeaky Plush Tennis Balls (Pack of 3)",
        "gigwi", "dogs", "beds-toys",
        "Gentle-on-enamel felt tennis balls with lively internal squeakers built for nonstop fetch.",
        "/images/prod-toys-bed.jpg", ["Fetch Toy", "Squeaky", "Value Pack"], False,
        {"Pack": "3 Squeaky Tennis Balls", "Size": "Medium (6.5 cm)"},
        [("GGW-TNB-3", "Pack of 3 Balls", 190, 399)],
    ),

    # ===================== CAT FOOD, TREATS, LITTER & TREES (16) =====================
    (
        "rc-persian-kitten-dry-cat",
        "Royal Canin Persian Kitten Breed-Specific Dry Cat Food",
        "royal-canin", "cats", "cat-food",
        "Ruby-shaped mini kibble made for Persian kittens' flat faces, supporting immune development and silky long hair.",
        "/images/prod-cat-dry-food.jpg", ["Kitten", "Breed Specific", "Bestseller"], True,
        {"Breed": "Persian Kitten (4-12m)"},
        [("RC-PKT-400G", "400g Pack", 400, 610), ("RC-PKT-2KG", "2 kg Pack", 2000, 2650)],
    ),
    (
        "rc-hairball-care-adult-cat",
        "Royal Canin Hairball Care Adult Dry Cat Food",
        "royal-canin", "cats", "cat-food",
        "Natural psyllium and insoluble fiber complex proven to double natural hairball elimination in 14 days.",
        "/images/prod-cat-dry-food.jpg", ["Adult", "Hairball Control"], False,
        {"Benefit": "2x Hairball Elimination"},
        [("RC-HBC-400G", "400g Pack", 400, 580), ("RC-HBC-2KG", "2 kg Pack", 2000, 2490)],
    ),
    (
        "rc-fit-32-adult-cat-dry",
        "Royal Canin Fit 32 Balanced Nutrition Adult Dry Cat Food",
        "royal-canin", "cats", "cat-food",
        "52 balanced nutrients for moderately active adult cats to maintain ideal weight, urinary health, and smooth hairball transit.",
        "/images/prod-cat-dry-food.jpg", ["Adult", "Bestseller"], False,
        {"Life Stage": "Adult Cats (1-7y)"},
        [("RC-F32-2KG", "2 kg Pack", 2000, 2150), ("RC-F32-4KG", "4 kg Pack", 4000, 3990)],
    ),
    (
        "rc-sterilised-37-adult-cat",
        "Royal Canin Sterilised 37 Neutered Adult Cat Dry Food",
        "royal-canin", "cats", "cat-food",
        "Moderate fat (12%) and L-carnitine formula preventing post-neutering weight gain while protecting urinary tract balance.",
        "/images/prod-cat-dry-food.jpg", ["Adult", "Weight Management", "Urinary Care"], False,
        {"Suitable For": "Neutered / Spayed Cats"},
        [("RC-S37-2KG", "2 kg Pack", 2000, 2350)],
    ),
    (
        "matisse-salmon-rice-adult-cat",
        "Matisse by Farmina Salmon & Rice Complete Adult Dry Cat Food",
        "matisse", "cats", "cat-food",
        "Italian super-premium salmon diet rich in Omega-3 fatty acids, taurine, and controlled pH minerals for urinary wellness.",
        "/images/prod-cat-dry-food.jpg", ["Adult", "Skin & Coat", "Imported"], False,
        {"Flavor": "Salmon & Rice", "Origin": "Italy"},
        [("MTS-SLM-1.5KG", "1.5 kg Pack", 1500, 1450), ("MTS-SLM-10KG", "10 kg Pack", 10000, 7450)],
    ),
    (
        "farmina-nd-quinoa-digestion-cat",
        "Farmina N&D Quinoa Digestion Lamb, Fennel & Mint Grain-Free Cat",
        "farmina-nd", "cats", "cat-food",
        "Grain-free functional digestion diet featuring grass-fed lamb, quinoa, and soothing fennel for sensitive feline tummies.",
        "/images/prod-cat-dry-food.jpg", ["Grain-Free", "Sensitive Stomach", "Imported"], False,
        {"Flavor": "Lamb, Fennel & Mint", "Origin": "Italy"},
        [("FRM-QDG-1.5KG", "1.5 kg Pack", 1500, 2100)],
    ),
    (
        "friskies-surfin-turfin-cat-dry",
        "Purina Friskies Surfin' & Turfin' Favourites Dry Cat Food",
        "friskies", "cats", "cat-food",
        "Playful mix of chicken, ocean whitefish, and salmon flavors fortified with taurine and antioxidants for everyday vitality.",
        "/images/prod-cat-dry-food.jpg", ["Adult", "Value Pack"], False,
        {"Flavor": "Chicken, Whitefish & Salmon"},
        [("FRK-ST-1.1KG", "1.1 kg Pack", 1100, 420), ("FRK-ST-3KG", "3 kg Pack", 3000, 1050)],
    ),
    (
        "purepet-ocean-fish-adult-cat",
        "Purepet Ocean Fish Everyday Adult Dry Cat Food",
        "purepet", "cats", "cat-food",
        "Affordable ocean fish dry meal enriched with prebiotics, probiotics, and taurine for healthy vision and digestion.",
        "/images/prod-cat-dry-food.jpg", ["Adult", "Value Pack"], False,
        {"Flavor": "Ocean Fish", "Origin": "India"},
        [("PRP-CAT-1.2KG", "1.2 kg Pack", 1200, 250), ("PRP-CAT-7KG", "7 kg Value Pack", 7000, 1299)],
    ),
    (
        "sheba-fine-flakes-tuna-pumpkin-wet",
        "Sheba Fine Flakes Tuna & Pumpkin in Gravy Wet Cat Pouches (Pack of 12)",
        "sheba", "cats", "cat-food",
        "Gourmet hand-flaked tuna paired with digestion-friendly pumpkin in delicate savory gravy.",
        "/images/prod-cat-wet-food.jpg", ["Adult", "Wet Food"], False,
        {"Flavor": "Tuna & Pumpkin", "Pack": "12 x 70g Pouches"},
        [("SHB-TP-12", "12 x 70g Box", 840, 840)],
    ),
    (
        "whiskas-ocean-fish-kitten-dry",
        "Whiskas Junior (2-12m) Ocean Fish & Milk Dry Kitten Food",
        "whiskas", "cats", "cat-food",
        "Crunchy milk-filled pockets rich in colostrum, calcium, and DHA for playful, healthy kittens.",
        "/images/prod-cat-dry-food.jpg", ["Kitten", "Bestseller"], False,
        {"Life Stage": "Kitten (2-12 Months)", "Flavor": "Ocean Fish & Milk"},
        [("WHK-KOF-1.1KG", "1.1 kg Pack", 1100, 440), ("WHK-KOF-3KG", "3 kg Pack", 3000, 1080)],
    ),
    (
        "meo-delite-tuna-cheese-wet",
        "Me-O Delite Real Tuna with Cheese in Jelly Wet Cat Pouches (Pack of 12)",
        "me-o", "cats", "cat-food",
        "Succulent chunks of real tuna topped with creamy cheese in moisture-rich jelly for picky adult cats.",
        "/images/prod-cat-wet-food.jpg", ["Adult", "Wet Food"], False,
        {"Flavor": "Tuna & Cheese", "Pack": "12 x 70g Pouches"},
        [("MEO-DLT-12", "12 x 70g Box", 840, 690)],
    ),
    (
        "trixie-sisal-cat-scratching-post",
        "Trixie Junior Sisal Cat Scratching Post with Plush Base & Toy Ball",
        "trixie", "cats", "cat-toys",
        "Natural wound sisal pillar (50 cm tall) topped with a dangling plush pom-pom to satisfy vertical stretching and claw care.",
        "/images/prod-toys-bed.jpg", ["Enrichment", "Kitten", "Adult"], True,
        {"Height": "50 cm", "Material": "Natural Sisal & Soft Plush"},
        [("TRX-SCP-50", "50 cm Scratching Post", 1800, 1395)],
    ),
    (
        "savic-nestor-hooded-litter-box",
        "Savic Nestor Hooded Cat Litter Box with Swing Door & Carbon Filter",
        "savic", "cats", "cat-litter",
        "Belgian-made enclosed litter tray with folding front hatch for effortless scooping and activated carbon odor filter.",
        "/images/prod-cat-litter.jpg", ["Odor Control", "Imported", "Bestseller"], True,
        {"Origin": "Belgium", "Size": "56 x 39 x 38.5 cm"},
        [("SVC-NST-STD", "Standard Hooded Tray", 1550, 2195)],
    ),
    (
        "emily-pets-tofu-flushable-litter",
        "Emily Pets 100% Natural Biodegradable Tofu Cat Litter — Green Tea",
        "emily-pets", "cats", "cat-litter",
        "99.9% dust-free plant-based pea-fiber pellets that clump in 3 seconds, smell like fresh green tea, and flush safely down the toilet.",
        "/images/prod-cat-litter.jpg", ["Organic", "Clumping", "Odor Control"], True,
        {"Material": "100% Natural Tofu / Pea Fiber", "Flushable": "Yes"},
        [("EMP-TOF-6L", "6L Pack (2.4 kg)", 2400, 599), ("EMP-TOF-18L", "Combo of 3 x 6L", 7200, 1649)],
    ),
    (
        "virbac-feluro-urinary-cat-suspension",
        "Virbac Feluro Palatable Urinary Tract Support Suspension for Cats",
        "virbac", "cats", "cat-food",
        "Vet-formulated hibiscus, green tea, and N-acetyl-D-glucosamine liquid supporting healthy feline bladder lining and stress reduction.",
        "/images/prod-supplements.jpg", ["Vet Recommended", "Urinary Care"], False,
        {"Volume": "60 ml + Dosing Syringe"},
        [("VRB-FLR-60ML", "60 ml Bottle + Syringe", 95, 1390)],
    ),
    (
        "huft-silvervine-catnip-dental-sticks",
        "HUFT Natural Silvervine & Catnip Dental Chew Sticks for Cats (Pack of 5)",
        "huft", "cats", "cat-treats",
        "100% natural Matatabi silvervine twigs wrapped with raffia and gall fruit that clean feline plaque and spark euphoric play.",
        "/images/prod-toys-bed.jpg", ["Catnip", "Dental Care", "Organic"], False,
        {"Pack": "5 Natural Chew Sticks", "Benefit": "Plaque Control & Play"},
        [("HUFT-SLV-5", "Pack of 5 Sticks", 45, 249)],
    ),

    # ===================== BIRDS, FISH & SMALL PETS (20) =====================
    (
        "versele-laga-prestige-budgies",
        "Versele-Laga Prestige Classic Belgian Seed Mix for Budgies",
        "versele-laga", "birds", "bird-food",
        "Dust-cleaned Belgian canary seed, yellow & red millet, and peeled oats crafted for vibrant plumage in budgerigars.",
        "/images/prod-bird-fish-food.jpg", ["Imported", "Bestseller"], True,
        {"Origin": "Belgium", "Birds": "Budgies & Parakeets"},
        [("VL-BDG-1KG", "1 kg Pack", 1000, 395), ("VL-BDG-4KG", "4 kg Value Pack", 4000, 1395)],
    ),
    (
        "versele-laga-nutribird-a21-handfeed",
        "Versele-Laga NutriBird A21 Complete Hand-Rearing Baby Bird Formula",
        "versele-laga", "birds", "bird-food",
        "Scientifically balanced probiotic hand-feeding formula trusted by avian vets and breeders for baby parrots, cockatiels, and lovebirds.",
        "/images/prod-bird-fish-food.jpg", ["Vet Recommended", "Imported"], False,
        {"Origin": "Belgium", "Life Stage": "Baby Birds / Hand-Rearing"},
        [("VL-A21-250G", "250g Pack", 250, 595), ("VL-A21-800G", "800g Tub", 800, 1495)],
    ),
    (
        "boltz-cuttlefish-bone-calcium-pack4",
        "Boltz 100% Natural Cuttlefish Bone Calcium Supplement for Birds (Pack of 4)",
        "boltz", "birds", "bird-accessories",
        "Natural sun-dried marine cuttlebone providing essential bioavailable calcium and natural beak-trimming exercise.",
        "/images/prod-bird-fish-food.jpg", ["Calcium Rich", "Organic"], False,
        {"Pack": "4 Natural Cuttlebones + Holders"},
        [("BLZ-CTF-4", "Pack of 4 Pieces", 120, 229)],
    ),
    (
        "jainsons-wooden-bird-ladder-perch",
        "Jainsons Natural Wood Bird Cage Climbing Ladder & Perch Combo",
        "jainsons", "birds", "bird-accessories",
        "Safe untreated hardwood 7-step climbing ladder with brass hooks to keep budgies, finches, and cockatiels agile.",
        "/images/prod-toys-bed.jpg", ["Enrichment", "Accessories"], False,
        {"Material": "Untreated Natural Wood", "Steps": "7-Step Ladder"},
        [("JNS-BLD-7", "7-Step Wood Ladder", 160, 249)],
    ),
    (
        "trixie-bird-bath-house-clipon",
        "Trixie Transparent Covered Clip-On Bird Bath House for Cages",
        "trixie", "birds", "bird-accessories",
        "Splash-free covered bathing tub that clips securely onto cage doors so pet birds can cool off happily in summer.",
        "/images/prod-toys-bed.jpg", ["Grooming", "Accessories"], False,
        {"Size": "13.5 x 14 x 13 cm"},
        [("TRX-BBH-1", "Clip-On Bird Bath", 170, 345)],
    ),
    (
        "vitapol-economic-cockatiel-food",
        "Vitapol Economic Complete Seed & Fruit Mix for Cockatiels",
        "vitapol", "birds", "bird-food",
        "Balanced European seed blend with millet, sunflower, oats, and dehydrated apple pieces for cockatiels and lovebirds.",
        "/images/prod-bird-fish-food.jpg", ["Imported", "Value Pack"], False,
        {"Origin": "Poland", "Birds": "Cockatiels & Lovebirds"},
        [("VTP-CKT-1.2KG", "1.2 kg Pack", 1200, 449)],
    ),
    (
        "pets-empire-parrot-play-stand",
        "Pets Empire Tabletop Wooden Parrot Play Gym & Perch Stand",
        "pets-empire", "birds", "bird-accessories",
        "Interactive tabletop play stand with stainless food cups, climbing ladder, and easy-clean drop tray for tame parrots.",
        "/images/prod-toys-bed.jpg", ["Enrichment", "Accessories"], False,
        {"Includes": "2 Steel Cups + Ladder + Swing"},
        [("PTE-PGM-1", "Tabletop Play Gym", 1450, 1599)],
    ),
    (
        "tetramin-tropical-fish-flakes",
        "TetraMin BioActive Complete Flake Food for Tropical Aquarium Fish",
        "tetra", "fish", "fish-food",
        "Clean-water German crisp flakes supporting immunity, vibrant colors, and healthy growth for all community freshwater fish.",
        "/images/prod-bird-fish-food.jpg", ["Aquatics", "Imported", "Bestseller"], True,
        {"Origin": "Germany", "Format": "Clean-Water Flakes"},
        [("TTR-MIN-52G", "52g Tin (250 ml)", 80, 450), ("TTR-MIN-100G", "100g Tin (500 ml)", 140, 795)],
    ),
    (
        "hikari-betta-biogold-pellets",
        "Hikari Betta Bio-Gold Floating Color-Enhancing Mini Pellets",
        "hikari", "fish", "fish-food",
        "Japanese staple diet formulated specifically for Siamese Fighting Fish (Bettas) with spirulina and astaxanthin for vivid finnage.",
        "/images/prod-bird-fish-food.jpg", ["Aquatics", "Color Enhancer", "Imported"], False,
        {"Origin": "Japan", "Fish": "Betta / Fighter Fish"},
        [("HKR-BTA-20G", "20g Zip Pouch", 30, 340)],
    ),
    (
        "seachem-stability-biofilter-starter",
        "Seachem Stability Rapid New Tank Beneficial Bacteria Starter",
        "seachem", "fish", "aquarium-care",
        "Prevents New Tank Syndrome by rapidly establishing aerobic and anaerobic bio-filter bacteria in freshwater and marine tanks.",
        "/images/prod-supplements.jpg", ["Aquatics", "Vet Recommended", "Imported"], False,
        {"Origin": "USA", "Benefit": "Instant Bio-Filter Cycling"},
        [("SCH-STB-100ML", "100 ml Bottle", 130, 695), ("SCH-STB-250ML", "250 ml Bottle", 300, 1295)],
    ),
    (
        "sobo-wp1000f-internal-aquarium-filter",
        "Sobo WP-1000F Submersible Internal Power Aquarium Filter (650 L/H)",
        "sobo", "fish", "aquarium-care",
        "Quiet 15W mechanical + biological sponge filter with built-in aeration venturi tube ideal for 1.5 to 3-foot home aquariums.",
        "/images/prod-bird-fish-food.jpg", ["Aquatics", "Equipment", "Bestseller"], False,
        {"Flow Rate": "650 L/hr", "Power": "15W Submersible"},
        [("SBO-1000F", "WP-1000F Internal Filter", 420, 449)],
    ),
    (
        "sobo-automatic-aquarium-heater-100w",
        "Sobo Automatic Thermostat Submersible Aquarium Heater (100W)",
        "sobo", "fish", "aquarium-care",
        "Explosion-resistant quartz glass heater with adjustable 20°C–34°C dial and suction clips to keep tropical fish stress-free.",
        "/images/prod-bird-fish-food.jpg", ["Aquatics", "Equipment"], False,
        {"Power": "100W (Up to 100L Tanks)", "Temp Range": "20-34°C"},
        [("SBO-HTR-100", "100W Thermostat Heater", 280, 399)],
    ),
    (
        "jainsons-aquarium-gravel-siphon",
        "Jainsons Hand-Pump Aquarium Gravel Vacuum & Water Changer Siphon",
        "jainsons", "fish", "aquarium-care",
        "Easy squeeze-bulb siphon tube that lifts trapped fish waste out of gravel during weekly 25% water changes.",
        "/images/prod-toys-bed.jpg", ["Aquatics", "Accessories"], False,
        {"Length": "1.7 Meters", "Valve": "Built-In Flow Filter"},
        [("JNS-SPH-17", "1.7m Gravel Siphon", 190, 229)],
    ),
    (
        "taiyo-turtle-floating-food-sticks",
        "Taiyo Calcium-Enriched Floating Reptile & Red-Eared Slider Turtle Sticks",
        "taiyo", "fish", "fish-food",
        "Calcium and Vitamin D3 fortified floating sticks promoting hard, healthy shells in aquatic turtles.",
        "/images/prod-bird-fish-food.jpg", ["Aquatics", "Calcium Rich", "Value Pack"], False,
        {"Suitable For": "Aquatic Turtles & Terrapins"},
        [("TYO-TRT-100G", "100g Bottle", 130, 165), ("TYO-TRT-500G", "500g Value Pack", 530, 499)],
    ),
    (
        "versele-laga-cuni-adult-rabbit",
        "Versele-Laga Complete Cuni Adult Extruded High-Fiber Rabbit Food",
        "versele-laga", "small-pets", "small-pet-food",
        "Cereal-free Belgian long-fiber extruded pellets enriched with timothy hay and carrot to prevent selective eating and dental spurs.",
        "/images/prod-bird-fish-food.jpg", ["Small Pet", "Grain-Free", "Imported", "Bestseller"], True,
        {"Origin": "Belgium", "Fiber": "20% Long Crude Fiber"},
        [("VL-CUN-500G", "500g Pack", 500, 495), ("VL-CUN-1.75KG", "1.75 kg Pack", 1750, 1450)],
    ),
    (
        "versele-laga-crispy-muesli-hamster",
        "Versele-Laga Crispy Muesli Complete Hamster, Gerbil & Rat Mix",
        "versele-laga", "small-pets", "small-pet-food",
        "Crunchy European blend of puffed grains, crunchy veggies, and tasty nuts formulated for Syrian and Dwarf hamsters.",
        "/images/prod-bird-fish-food.jpg", ["Small Pet", "Imported"], False,
        {"Origin": "Belgium", "Pets": "Hamsters, Gerbils, Mice"},
        [("VL-HMS-400G", "400g Pack", 400, 360), ("VL-HMS-1KG", "1 kg Pack", 1000, 795)],
    ),
    (
        "boltz-timothy-hay-first-cut",
        "Boltz 100% Natural First-Cut Green Timothy Hay for Adult Rabbits",
        "boltz", "small-pets", "small-pet-food",
        "High-fiber, low-calcium sun-cured timothy grass supporting essential gut motility and continuous tooth wear.",
        "/images/prod-bird-fish-food.jpg", ["Small Pet", "Organic", "Dental Care"], False,
        {"Pets": "Adult Rabbits, Guinea Pigs, Chinchillas"},
        [("BLZ-TMH-500G", "500g Pack", 500, 299), ("BLZ-TMH-1KG", "1 kg Pack", 1000, 549)],
    ),
    (
        "chipsi-citrus-wood-shavings-bedding",
        "Chipsi Citrus Fresh Dust-Free Softwood Shavings Small Pet Bedding",
        "chipsi", "small-pets", "small-pet-care",
        "German hygiene-tested softwood shavings with natural organic lemon freshness for odor-free hamster and guinea pig cages.",
        "/images/prod-cat-litter.jpg", ["Small Pet", "Odor Control", "Imported"], False,
        {"Origin": "Germany", "Scent": "Natural Citrus"},
        [("CHP-BDG-1KG", "15L Pack (1 kg)", 1000, 349)],
    ),
    (
        "trixie-mineral-salt-chew-stone",
        "Trixie Natural Mineral & Salt Nibbling Block for Rabbits & Hamsters",
        "trixie", "small-pets", "small-pet-care",
        "Cage-mountable mineral block supplying trace electrolytes while keeping continuously growing rodent incisors trim.",
        "/images/prod-toys-bed.jpg", ["Small Pet", "Dental Care"], False,
        {"Mount": "Wire Cage Holder Included"},
        [("TRX-MNS-1", "110g Mineral Stone", 110, 175)],
    ),
    (
        "savic-biba-drip-free-water-bottle",
        "Savic Biba Stainless-Nozzle Drip-Free Rabbit Water Bottle (500 ml)",
        "savic", "small-pets", "small-pet-care",
        "Belgian ball-bearing stainless steel drinking spout that keeps cage bedding dry and water fresh all day.",
        "/images/prod-toys-bed.jpg", ["Small Pet", "Accessories", "Imported"], False,
        {"Capacity": "500 ml", "Origin": "Belgium"},
        [("SVC-BBA-500", "500 ml Bottle", 130, 395)],
    ),
]


def run_ultra_seed():
    rng = random.Random(2027)
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT slug, id FROM pet_types")
            pet_ids = dict(cur.fetchall())

            cur.execute("SELECT slug, id FROM categories")
            cat_ids = dict(cur.fetchall())

            for name, slug in ULTRA_BRANDS:
                cur.execute(
                    "INSERT INTO brands (name, slug) VALUES (%s, %s) ON CONFLICT (slug) DO NOTHING",
                    (name, slug),
                )
            cur.execute("SELECT slug, id FROM brands")
            brand_ids = dict(cur.fetchall())

            cur.execute("SELECT id, slug FROM shops ORDER BY id")
            shops = cur.fetchall()

            added_p = 0
            added_v = 0
            added_l = 0

            for slug, name, brand_slug, pet_slug, cat_slug, desc, img, tags, featured, specs, variants in ULTRA_PRODUCTS:
                cur.execute("SELECT id FROM master_products WHERE slug = %s", (slug,))
                if cur.fetchone():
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
                pid = cur.fetchone()[0]
                added_p += 1

                for sku, label, grams, mrp in variants:
                    cur.execute(
                        """
                        INSERT INTO product_variants (master_product_id, sku, label, weight_grams, mrp_inr, is_active)
                        VALUES (%s, %s, %s, %s, %s, TRUE)
                        ON CONFLICT (sku) DO NOTHING
                        RETURNING id
                        """,
                        (pid, sku, label, grams, mrp),
                    )
                    vrow = cur.fetchone()
                    if not vrow:
                        continue
                    vid = vrow[0]
                    added_v += 1

                    num_shops = rng.choice([2, 3, 4])
                    chosen = rng.sample(shops, k=min(num_shops, len(shops)))
                    for shop_id, _ in chosen:
                        discount = rng.uniform(0.84, 0.98)
                        store_price = max(50, round(mrp * discount / 5) * 5)
                        stock = rng.choice([4, 8, 12, 18, 25, 35])
                        cur.execute(
                            """
                            INSERT INTO shop_listings (shop_id, variant_id, price_inr, stock_qty, low_stock_threshold, is_active)
                            VALUES (%s, %s, %s, %s, 5, TRUE)
                            ON CONFLICT (shop_id, variant_id) DO NOTHING
                            """,
                            (shop_id, vid, store_price, stock),
                        )
                        added_l += 1

            conn.commit()
            cur.execute("SELECT COUNT(*) FROM master_products")
            tp = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM product_variants")
            tv = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM shop_listings")
            tl = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM brands")
            tb = cur.fetchone()[0]
            cur.execute("""
                SELECT pt.name, COUNT(mp.id)
                FROM pet_types pt LEFT JOIN master_products mp ON mp.pet_type_id = pt.id
                GROUP BY pt.id ORDER BY pt.display_order
            """)
            by_pet = cur.fetchall()
            print(f"Ultra catalog added: +{added_p} products, +{added_v} variants, +{added_l} shop listings.")
            print(f"GRAND TOTALS: {tp} master products | {tv} variants | {tl} shop-priced listings | {tb} brands")
            print("By Pet:", by_pet)


if __name__ == "__main__":
    run_ultra_seed()
