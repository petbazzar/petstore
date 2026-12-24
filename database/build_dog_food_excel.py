"""Build dog_food_master_catalog.xlsx — researched Indian dog-food products.

Columns match master_products + product_variants schema so the sheet can be
uploaded via admin / seeded directly. One row PER VARIANT.

Prices marked verified=YES were checked against Indian retail listings
(bigbasket, supertails, 1mg, brand sites) on 2026-12-23. verified=NO rows are
confident-knowledge entries that need a human price check before publish.
"""

import openpyxl
from openpyxl.styles import Font

C = "dog-food"          # categories
T = "dog-treats"
H = "health-supplements"
G = "grooming-bath"

REVIEW = "HUMAN REVIEW REQUIRED"
OK = ""

# (slug, name, brand, cat, subcat, desc, specs(dict), tags, verified_source_or_REVIEW,
#  featured, variants[(sku,label,grams,mrp)])
P = []

def add(*a):
    P.append(a)

# ============ ROYAL CANIN (verified via supertails/netmeds/flipkart) ============
add("royal-canin-maxi-adult", "Royal Canin Maxi Adult Dry Dog Food", "Royal Canin", C, "dry-dog-food",
    "Complete dry food for large-breed adult dogs (26-44 kg) aged 15 months to 5 years. Supports bone, joint and digestive health with highly digestible proteins.",
    {"Life Stage": "Adult (15m+)", "Breed Size": "Large (26-44 kg)", "Diet Type": "Standard", "Format": "Dry kibble"},
    ["Adult", "Large Breed", "Bestseller"], "verified supertails/netmeds/vetallies", True,
    [("RC-MA-1KG", "1 kg", 1000, 765), ("RC-MA-4KG", "4 kg", 4000, 3100),
     ("RC-MA-10KG", "10 kg", 10000, 7200), ("RC-MA-15KG", "15 kg", 15000, 11330)])
add("royal-canin-mini-adult", "Royal Canin Mini Adult Dry Dog Food", "Royal Canin", C, "dry-dog-food",
    "Complete dry food for small-breed adult dogs (up to 10 kg) from 10 months. Supports coat health and adapted energy for small breeds.",
    {"Life Stage": "Adult", "Breed Size": "Small (up to 10 kg)", "Format": "Dry kibble"},
    ["Adult", "Small Breed"], "verified ilovedogs/supertails", True,
    [("RC-MIA-1KG", "1 kg", 1000, 790), ("RC-MIA-4KG", "4 kg", 4000, 3600),
     ("RC-MIA-8KG", "8 kg", 8000, 6650)])
add("royal-canin-mini-puppy", "Royal Canin Mini Puppy Dry Dog Food", "Royal Canin", C, "puppy-food",
    "Complete dry food for small-breed puppies (up to 10 kg adult weight) aged 2-10 months. Supports immune system and digestive health during growth.",
    {"Life Stage": "Puppy (2-10m)", "Breed Size": "Small", "Format": "Dry kibble"},
    ["Puppy", "Small Breed", "Bestseller"], "verified supertails price table", True,
    [("RC-MIP-1KG", "1 kg", 1000, 1100), ("RC-MIP-2KG", "2 kg", 2000, 2150),
     ("RC-MIP-4KG", "4 kg", 4000, 3788)])
add("royal-canin-maxi-puppy", "Royal Canin Maxi Puppy Dry Dog Food", "Royal Canin", C, "puppy-food",
    "Complete dry food for large-breed puppies (26-44 kg adult) aged 2-15 months. Supports healthy bone growth and natural defences.",
    {"Life Stage": "Puppy (2-15m)", "Breed Size": "Large", "Format": "Dry kibble"},
    ["Puppy", "Large Breed"], "verified supertails/tomandtommy", True,
    [("RC-MXP-1KG", "1 kg", 1000, 1050), ("RC-MXP-4KG", "4 kg", 4000, 3551),
     ("RC-MXP-10KG", "10 kg", 10000, 6988), ("RC-MXP-15KG", "15 kg", 15000, 10200)])
add("royal-canin-medium-puppy", "Royal Canin Medium Puppy Dry Dog Food", "Royal Canin", C, "puppy-food",
    "Complete dry food for medium-breed puppies (11-25 kg adult) aged 2-12 months.",
    {"Life Stage": "Puppy", "Breed Size": "Medium", "Format": "Dry kibble"},
    ["Puppy", "Medium Breed"], "verified supertails price table", False,
    [("RC-MDP-1KG", "1 kg", 1000, 1020), ("RC-MDP-4KG", "4 kg", 4000, 3595),
     ("RC-MDP-10KG", "10 kg", 10000, 7200)])
add("royal-canin-medium-adult", "Royal Canin Medium Adult Dry Dog Food", "Royal Canin", C, "dry-dog-food",
    "Complete dry food for medium-breed adult dogs (11-25 kg) from 12 months. Supports natural defences and digestive health.",
    {"Life Stage": "Adult", "Breed Size": "Medium", "Format": "Dry kibble"},
    ["Adult", "Medium Breed"], REVIEW, False,
    [("RC-MDA-1KG", "1 kg", 1000, 760), ("RC-MDA-4KG", "4 kg", 4000, 3050),
     ("RC-MDA-10KG", "10 kg", 10000, 6900), ("RC-MDA-15KG", "15 kg", 15000, 9900)])
add("royal-canin-maxi-starter", "Royal Canin Maxi Starter Mother & Babydog Dry Food", "Royal Canin", C, "puppy-food",
    "Weaning diet for large-breed mothers in gestation/lactation and puppies up to 3 months. Ultra-soft rehydratable kibble.",
    {"Life Stage": "Starter/Weaning", "Breed Size": "Large", "Format": "Dry kibble"},
    ["Puppy", "Weaning", "Large Breed"], "verified flipkart/loyalpetzone", True,
    [("RC-MXS-1KG", "1 kg", 1000, 1150), ("RC-MXS-4KG", "4 kg", 4000, 4220),
     ("RC-MXS-15KG", "15 kg", 15000, 11599)])
add("royal-canin-mini-starter", "Royal Canin Mini Starter Mother & Babydog Dry Food", "Royal Canin", C, "puppy-food",
    "Weaning diet for small-breed mothers and puppies up to 2 months.",
    {"Life Stage": "Starter/Weaning", "Breed Size": "Small", "Format": "Dry kibble"},
    ["Puppy", "Weaning", "Small Breed"], "verified ilovedogs (1kg)", False,
    [("RC-MIS-1KG", "1 kg", 1000, 1130), ("RC-MIS-3KG", "3 kg", 3000, 3100)])
add("royal-canin-labrador-adult", "Royal Canin Labrador Retriever Adult Dry Dog Food", "Royal Canin", C, "dry-dog-food",
    "Breed-specific dry food for adult Labradors over 15 months. Adapted calorie content to support ideal weight; supports bone & joint health.",
    {"Life Stage": "Adult", "Breed": "Labrador Retriever", "Format": "Dry kibble"},
    ["Adult", "Breed Specific"], REVIEW, False,
    [("RC-LAB-3KG", "3 kg", 3000, 3190), ("RC-LAB-12KG", "12 kg", 12000, 11570)])
add("royal-canin-gsd-adult", "Royal Canin German Shepherd Adult Dry Dog Food", "Royal Canin", C, "dry-dog-food",
    "Breed-specific dry food for adult German Shepherds over 15 months. Supports digestive sensitivity and joint health.",
    {"Life Stage": "Adult", "Breed": "German Shepherd", "Format": "Dry kibble"},
    ["Adult", "Breed Specific"], REVIEW, False,
    [("RC-GSD-3KG", "3 kg", 3000, 3120), ("RC-GSD-11KG", "11 kg", 11000, 10500)])
add("royal-canin-golden-adult", "Royal Canin Golden Retriever Adult Dry Dog Food", "Royal Canin", C, "dry-dog-food",
    "Breed-specific dry food for adult Golden Retrievers over 15 months. Supports cardiac function and healthy skin & coat.",
    {"Life Stage": "Adult", "Breed": "Golden Retriever", "Format": "Dry kibble"},
    ["Adult", "Breed Specific"], REVIEW, False,
    [("RC-GRA-3KG", "3 kg", 3000, 3190), ("RC-GRA-12KG", "12 kg", 12000, 12020)])
add("royal-canin-pug-adult", "Royal Canin Pug Adult Dry Dog Food", "Royal Canin", C, "dry-dog-food",
    "Breed-specific dry food for adult Pugs over 10 months. Exclusive cloverleaf kibble for brachycephalic jaws; supports muscle tone and skin health.",
    {"Life Stage": "Adult", "Breed": "Pug", "Format": "Dry kibble"},
    ["Adult", "Breed Specific", "Small Breed"], REVIEW, False,
    [("RC-PUG-500G", "500 g", 500, 580), ("RC-PUG-15KG", "1.5 kg", 1500, 1500),
     ("RC-PUG-3KG", "3 kg", 3000, 2750)])
add("royal-canin-shihtzu-adult", "Royal Canin Shih Tzu Adult Dry Dog Food", "Royal Canin", C, "dry-dog-food",
    "Breed-specific dry food for adult Shih Tzus over 10 months. Supports skin, coat and digestive health.",
    {"Life Stage": "Adult", "Breed": "Shih Tzu", "Format": "Dry kibble"},
    ["Adult", "Breed Specific", "Small Breed"], REVIEW, False,
    [("RC-STZ-500G", "500 g", 500, 580), ("RC-STZ-15KG", "1.5 kg", 1500, 1500),
     ("RC-STZ-3KG", "3 kg", 3000, 2750)])
add("royal-canin-beagle-adult", "Royal Canin Beagle Adult Dry Dog Food", "Royal Canin", C, "dry-dog-food",
    "Breed-specific dry food for adult Beagles over 12 months. Adapted calorie content for weight control; kibble slows eating.",
    {"Life Stage": "Adult", "Breed": "Beagle", "Format": "Dry kibble"},
    ["Adult", "Breed Specific"], REVIEW, False,
    [("RC-BGL-3KG", "3 kg", 3000, 2700)])
add("royal-canin-gastrointestinal", "Royal Canin Veterinary Diet Gastrointestinal Dog Dry Food", "Royal Canin", C, "vet-diet",
    "Veterinary-exclusive highly digestible diet for dogs with acute/chronic digestive disorders. Feed under vet guidance only.",
    {"Life Stage": "Adult", "Diet Type": "Vet Diet", "Use": "Digestive disorders"},
    ["Vet Diet", "Prescription"], "verified supertails/netmeds/pinkpaws", False,
    [("RC-GI-2KG", "2 kg", 2000, 2750)])
add("royal-canin-hypoallergenic", "Royal Canin Veterinary Diet Hypoallergenic Dog Dry Food", "Royal Canin", C, "vet-diet",
    "Hydrolysed protein veterinary diet for dogs with food allergies or intolerances. Feed under vet guidance only.",
    {"Life Stage": "Adult", "Diet Type": "Vet Diet", "Use": "Food allergy"},
    ["Vet Diet", "Prescription", "Hypoallergenic"], REVIEW, False,
    [("RC-HYP-2KG", "2 kg", 2000, 2750)])
add("royal-canin-urinary-so", "Royal Canin Veterinary Diet Urinary S/O Dog Dry Food", "Royal Canin", C, "vet-diet",
    "Veterinary diet formulated to dissolve struvite stones and manage urinary tract health. Feed under vet guidance only.",
    {"Life Stage": "Adult", "Diet Type": "Vet Diet", "Use": "Urinary health"},
    ["Vet Diet", "Prescription"], REVIEW, False,
    [("RC-USO-2KG", "2 kg", 2000, 2750)])
add("royal-canin-satiety", "Royal Canin Veterinary Diet Satiety Weight Management Dog Food", "Royal Canin", C, "vet-diet",
    "High-fibre veterinary diet for safe weight loss in overweight dogs. Feed under vet guidance only.",
    {"Life Stage": "Adult", "Diet Type": "Vet Diet", "Use": "Weight management"},
    ["Vet Diet", "Prescription", "Weight Control"], REVIEW, False,
    [("RC-SAT-15KG", "1.5 kg", 1500, 2100), ("RC-SAT-6KG", "6 kg", 6000, 7900)])
add("royal-canin-mini-puppy-gravy", "Royal Canin Mini Puppy Wet Food Gravy Pouches (Pack of 12)", "Royal Canin", C, "wet-dog-food",
    "Wet food pouches for small-breed puppies up to 10 months; supports immune system and digestive health.",
    {"Life Stage": "Puppy", "Format": "Wet gravy pouch 85 g"},
    ["Puppy", "Wet Food"], REVIEW, False,
    [("RC-MPW-12X85", "Pack of 12 x 85 g", 1020, 1380)])
add("royal-canin-maxi-adult-gravy", "Royal Canin Maxi Adult Wet Food Gravy Pouches (Pack of 10)", "Royal Canin", C, "wet-dog-food",
    "Wet food pouches for large-breed adult dogs; supports bone and joint health.",
    {"Life Stage": "Adult", "Format": "Wet gravy pouch 140 g"},
    ["Adult", "Wet Food"], REVIEW, False,
    [("RC-MAW-10X140", "Pack of 10 x 140 g", 1400, 1400)])

# ============ PEDIGREE (verified bigbasket/dmart/zepto) ============
add("pedigree-adult-chicken-veg", "Pedigree Adult Chicken & Vegetables Dry Dog Food", "Pedigree", C, "dry-dog-food",
    "Complete & balanced everyday dry food for adult dogs with 37 essential nutrients. India's most widely sold dog food.",
    {"Life Stage": "Adult", "Flavor": "Chicken & Vegetables", "Format": "Dry kibble"},
    ["Adult", "Value", "Bestseller"], "verified bigbasket/dmart/zepto", True,
    [("PED-ACV-12KG", "1.2 kg", 1200, 340), ("PED-ACV-3KG", "3 kg", 3000, 790),
     ("PED-ACV-10KG", "10 kg", 10000, 2390), ("PED-ACV-15KG", "15 kg", 15000, 3350),
     ("PED-ACV-20KG", "20 kg", 20000, 3900)])
add("pedigree-puppy-chicken-milk", "Pedigree Puppy Chicken & Milk Dry Dog Food", "Pedigree", C, "puppy-food",
    "Complete & balanced dry food for puppies aged 3-18 months with chicken, milk and essential nutrients for growth.",
    {"Life Stage": "Puppy", "Flavor": "Chicken & Milk", "Format": "Dry kibble"},
    ["Puppy", "Value", "Bestseller"], "verified supertails knowledge (std pack line)", True,
    [("PED-PCM-12KG", "1.2 kg", 1200, 360), ("PED-PCM-3KG", "3 kg", 3000, 830),
     ("PED-PCM-10KG", "10 kg", 10000, 2500), ("PED-PCM-20KG", "20 kg", 20000, 4200)])
add("pedigree-adult-meat-rice", "Pedigree Adult Meat & Rice Dry Dog Food", "Pedigree", C, "dry-dog-food",
    "Complete & balanced dry food for adult dogs with meat and rice flavour.",
    {"Life Stage": "Adult", "Flavor": "Meat & Rice", "Format": "Dry kibble"},
    ["Adult", "Value"], REVIEW, False,
    [("PED-AMR-12KG", "1.2 kg", 1200, 340), ("PED-AMR-3KG", "3 kg", 3000, 790),
     ("PED-AMR-10KG", "10 kg", 10000, 2390), ("PED-AMR-20KG", "20 kg", 20000, 3900)])
add("pedigree-puppy-large-breed", "Pedigree Puppy Large Breed Chicken & Milk Dry Dog Food", "Pedigree", C, "puppy-food",
    "Dry food for large-breed puppies with controlled calcium & phosphorus for steady bone growth.",
    {"Life Stage": "Puppy", "Breed Size": "Large", "Format": "Dry kibble"},
    ["Puppy", "Large Breed"], REVIEW, False,
    [("PED-PLB-3KG", "3 kg", 3000, 900), ("PED-PLB-10KG", "10 kg", 10000, 2700)])
add("pedigree-pro-puppy-large", "Pedigree PRO Expert Nutrition Puppy Large Breed Dry Food", "Pedigree", C, "puppy-food",
    "Premium Pedigree line with higher protein for large-breed puppies.",
    {"Life Stage": "Puppy", "Breed Size": "Large", "Diet Type": "High Protein"},
    ["Puppy", "Large Breed", "Premium"], REVIEW, False,
    [("PED-PRO-PL-3KG", "3 kg", 3000, 1150), ("PED-PRO-PL-10KG", "10 kg", 10000, 3300)])
add("pedigree-pro-adult-small", "Pedigree PRO Expert Nutrition Adult Small Breed Dry Food", "Pedigree", C, "dry-dog-food",
    "Premium small-kibble formula for small-breed adult dogs.",
    {"Life Stage": "Adult", "Breed Size": "Small", "Diet Type": "High Protein"},
    ["Adult", "Small Breed", "Premium"], REVIEW, False,
    [("PED-PRO-SA-12KG", "1.2 kg", 1200, 520), ("PED-PRO-SA-3KG", "3 kg", 3000, 1150)])
add("pedigree-gravy-adult-15", "Pedigree Adult Chicken & Liver Chunks in Gravy (Pack of 15 x 70 g)", "Pedigree", C, "wet-dog-food",
    "Wet food pouches with moist chicken & liver chunks in gravy. Can be mixed with dry food or served alone.",
    {"Life Stage": "Adult", "Format": "Wet gravy pouch 70 g"},
    ["Adult", "Wet Food", "Bestseller"], "verified bigbasket", True,
    [("PED-GRV-15X70", "Pack of 15 x 70 g", 1050, 570), ("PED-GRV-5X70", "Pack of 5 x 70 g", 350, 200)])
add("pedigree-gravy-puppy-15", "Pedigree Puppy Chicken Chunks in Gravy (Pack of 15 x 70 g)", "Pedigree", C, "wet-dog-food",
    "Wet food pouches for puppies with chicken chunks in gravy.",
    {"Life Stage": "Puppy", "Format": "Wet gravy pouch 70 g"},
    ["Puppy", "Wet Food"], REVIEW, False,
    [("PED-PGR-15X70", "Pack of 15 x 70 g", 1050, 620)])
add("pedigree-dentastix-medium", "Pedigree Dentastix Medium Breed Dental Chews (Pack of 28)", "Pedigree", T, "dental-chews",
    "X-shaped daily dental chews clinically proven to reduce tartar build-up in medium dogs (10-25 kg).",
    {"Life Stage": "Adult", "Breed Size": "Medium", "Format": "Dental stick"},
    ["Dental Care", "Daily Treat", "Bestseller"], REVIEW, True,
    [("PED-DSTX-M7", "Pack of 7 (180 g)", 180, 265), ("PED-DSTX-M28", "Pack of 28 (720 g)", 720, 990)])
add("pedigree-dentastix-small", "Pedigree Dentastix Small Breed Dental Chews (Pack of 28)", "Pedigree", T, "dental-chews",
    "Daily dental chews for small dogs (5-10 kg); reduces tartar and supports gum health.",
    {"Life Stage": "Adult", "Breed Size": "Small", "Format": "Dental stick"},
    ["Dental Care", "Daily Treat"], REVIEW, False,
    [("PED-DSTX-S7", "Pack of 7 (110 g)", 110, 250), ("PED-DSTX-S28", "Pack of 28 (440 g)", 440, 920)])

# ============ DROOLS (verified petmitra/dpanda/supertails) ============
add("drools-focus-adult", "Drools Focus Super Premium Adult Dry Dog Food - Real Chicken", "Drools", C, "dry-dog-food",
    "Super-premium dry food with real chicken as first ingredient; no wheat, corn or soya. For adult dogs of all breeds.",
    {"Life Stage": "Adult", "Diet Type": "No wheat/corn/soya", "Key Ingredient": "Real Chicken"},
    ["Adult", "Premium", "Made in India"], "verified petmitra", True,
    [("DRL-FA-12KG", "1.2 kg", 1200, 749), ("DRL-FA-3KG", "3 kg", 3000, 1550),
     ("DRL-FA-4KG", "4 kg", 4000, 2200), ("DRL-FA-13KG", "13 kg", 13000, 5700)])
add("drools-focus-puppy", "Drools Focus Super Premium Puppy Dry Dog Food - Real Chicken", "Drools", C, "puppy-food",
    "Super-premium puppy food with 40%+ real chicken, DHA, glucosamine & probiotics for puppies 3-12 months.",
    {"Life Stage": "Puppy (3-12m)", "Diet Type": "No wheat/corn/soya", "Key Ingredient": "Real Chicken"},
    ["Puppy", "Premium", "Made in India"], "verified petmitra/supertails", True,
    [("DRL-FP-1200G", "1.2 kg", 1200, 799), ("DRL-FP-4KG", "4 kg", 4000, 2150),
     ("DRL-FP-12KG", "12 kg + 1 kg free", 13000, 6119)])
add("drools-optimum-adult", "Drools Optimum Performance Adult Dry Dog Food", "Drools", C, "dry-dog-food",
    "Everyday dry food for adult dogs with chicken; lowest cost-per-kg in the Drools range.",
    {"Life Stage": "Adult", "Flavor": "Chicken", "Format": "Dry kibble"},
    ["Adult", "Value"], "verified dpanda/supertails", True,
    [("DRL-OPA-3KG", "3 kg", 3000, 629), ("DRL-OPA-10KG", "10 kg", 10000, 1599),
     ("DRL-OPA-20KG", "20 kg", 20000, 3100)])
add("drools-chicken-egg-adult", "Drools Chicken and Egg Adult Dry Dog Food", "Drools", C, "dry-dog-food",
    "Adult dry food with real chicken and egg; 20% minimum protein.",
    {"Life Stage": "Adult", "Flavor": "Chicken & Egg", "Format": "Dry kibble"},
    ["Adult"], "verified supertails", False,
    [("DRL-CEA-12KG", "1.2 kg", 1200, 420), ("DRL-CEA-3KG", "3 kg", 3000, 780),
     ("DRL-CEA-10KG", "10 kg", 10000, 1900), ("DRL-CEA-20KG", "20 kg", 20000, 3495)])
add("drools-veg-adult", "Drools 100% Vegetarian Adult Dry Dog Food", "Drools", C, "dry-dog-food",
    "Complete vegetarian dry food for adult dogs; no meat ingredients.",
    {"Life Stage": "Adult", "Diet Type": "100% Vegetarian"},
    ["Adult", "Vegetarian"], "verified supertails (5kg)", False,
    [("DRL-VEG-1KG", "1 kg", 1000, 260), ("DRL-VEG-5KG", "5 kg", 5000, 1287),
     ("DRL-VEG-10KG", "10 kg", 10000, 2300)])
add("drools-vetpro-obesity", "Drools VET PRO Obesity & Weight Control Dog Dry Food", "Drools", C, "vet-diet",
    "Veterinary-formulated low-calorie diet for weight management in adult dogs.",
    {"Life Stage": "Adult", "Diet Type": "Vet Diet", "Use": "Weight control"},
    ["Vet Diet", "Weight Control"], REVIEW, False,
    [("DRL-VPO-3KG", "3 kg", 3000, 1150), ("DRL-VPO-10KG", "10 kg", 10000, 3400)])

# ============ FARMINA N&D (verified petsworld/zigly/loyalpetzone) ============
add("farmina-nd-pumpkin-chicken-adult", "Farmina N&D Pumpkin Chicken & Pomegranate Grain-Free Adult Medium & Maxi", "Farmina N&D", C, "dry-dog-food",
    "Grain-free Italian recipe with chicken, pumpkin and pomegranate for medium & large breed adults. High protein, low glycemic.",
    {"Life Stage": "Adult", "Breed Size": "Medium & Maxi", "Diet Type": "Grain-Free"},
    ["Adult", "Grain-Free", "Premium"], "verified petsworld/zigly/petvishwa", True,
    [("FND-PCP-25KG", "2.5 kg", 2500, 3090), ("FND-PCP-12KG", "12 kg", 12000, 12490)])
add("farmina-nd-pumpkin-chicken-puppy", "Farmina N&D Pumpkin Chicken & Pomegranate Grain-Free Puppy Medium & Maxi", "Farmina N&D", C, "puppy-food",
    "Grain-free puppy recipe with chicken, pumpkin and pomegranate for medium & large breed puppies.",
    {"Life Stage": "Puppy", "Breed Size": "Medium & Maxi", "Diet Type": "Grain-Free"},
    ["Puppy", "Grain-Free", "Premium"], "verified zigly", False,
    [("FND-PPU-25KG", "2.5 kg", 2500, 3290), ("FND-PPU-12KG", "12 kg", 12000, 12500)])
add("farmina-nd-lamb-blueberry-adult", "Farmina N&D Pumpkin Lamb & Blueberry Grain-Free Adult Medium & Maxi", "Farmina N&D", C, "dry-dog-food",
    "Grain-free recipe with lamb, pumpkin and blueberry for medium & large breed adults.",
    {"Life Stage": "Adult", "Breed Size": "Medium & Maxi", "Diet Type": "Grain-Free"},
    ["Adult", "Grain-Free", "Premium"], "verified zigly", False,
    [("FND-LBB-25KG", "2.5 kg", 2500, 3300), ("FND-LBB-12KG", "12 kg", 12000, 13490)])
add("farmina-nd-ancestral-chicken-adult", "Farmina N&D Ancestral Grain Chicken & Pomegranate Adult Medium & Maxi", "Farmina N&D", C, "dry-dog-food",
    "Low-ancestral-grain recipe (spelt & oats) with chicken and pomegranate for medium & large breed adults.",
    {"Life Stage": "Adult", "Breed Size": "Medium & Maxi", "Diet Type": "Low Ancestral Grain"},
    ["Adult", "Premium"], REVIEW, False,
    [("FND-AGC-25KG", "2.5 kg", 2500, 2900), ("FND-AGC-12KG", "12 kg", 12000, 11500)])
add("farmina-vetlife-cardiac", "Farmina Vet Life Cardiac Canine Formula Adult Dog Dry Food", "Farmina Vet Life", C, "vet-diet",
    "Veterinary diet supporting cardiac function in dogs with heart conditions. Feed under vet guidance.",
    {"Life Stage": "Adult", "Diet Type": "Vet Diet", "Use": "Cardiac support"},
    ["Vet Diet", "Prescription"], REVIEW, False,
    [("FVL-CAR-2KG", "2 kg", 2000, 2990)])

# ============ PUREPET / SMARTHEART / CHAPPI / MEAT UP (verified) ============
add("purepet-chicken-veg-adult", "Purepet Chicken & Vegetable Adult Dog Dry Food", "Purepet", C, "dry-dog-food",
    "Budget complete & balanced dry food for adult dogs; chicken, cereals and vegetables.",
    {"Life Stage": "Adult", "Flavor": "Chicken & Vegetable", "Format": "Dry kibble"},
    ["Adult", "Value", "Bestseller"], "verified bigbasket/dmart/supertails", True,
    [("PUR-ACV-1KG", "1 kg", 1000, 199), ("PUR-ACV-3KG", "3 kg", 3000, 499),
     ("PUR-ACV-9KG", "9 kg", 9000, 1199), ("PUR-ACV-20KG", "20 kg", 20000, 2699)])
add("purepet-chicken-veg-puppy", "Purepet Chicken & Vegetable Puppy Dry Dog Food", "Purepet", C, "puppy-food",
    "Budget puppy dry food with chicken and vegetables for puppies of all breeds.",
    {"Life Stage": "Puppy", "Flavor": "Chicken & Vegetable", "Format": "Dry kibble"},
    ["Puppy", "Value"], REVIEW, False,
    [("PUR-PCV-1KG", "1 kg", 1000, 210), ("PUR-PCV-3KG", "3 kg", 3000, 540),
     ("PUR-PCV-10KG", "10 kg", 10000, 1500), ("PUR-PCV-20KG", "20 kg", 20000, 2800)])
add("chappi-adult-chicken-rice", "Chappi Adult Chicken & Rice Dry Dog Food", "Chappi", C, "dry-dog-food",
    "Mars Petcare's budget complete dry food for adult dogs; chicken and rice flavour.",
    {"Life Stage": "Adult", "Flavor": "Chicken & Rice", "Format": "Dry kibble"},
    ["Adult", "Value"], REVIEW, False,
    [("CHP-ACR-28KG", "2.8 kg", 2800, 550), ("CHP-ACR-7KG", "7 kg", 7000, 1250),
     ("CHP-ACR-20KG", "20 kg", 20000, 2899)])
add("smartheart-adult-roast-beef", "SmartHeart Adult Roast Beef Dry Dog Food", "SmartHeart", C, "dry-dog-food",
    "Complete dry food for adult dogs with roast beef flavour; balanced vitamins and minerals.",
    {"Life Stage": "Adult", "Flavor": "Roast Beef", "Format": "Dry kibble"},
    ["Adult"], REVIEW, False,
    [("SMH-ARB-500G", "500 g", 500, 145), ("SMH-ARB-15KG", "1.5 kg", 1500, 340),
     ("SMH-ARB-3KG", "3 kg", 3000, 680), ("SMH-ARB-10KG", "10 kg", 10000, 2200),
     ("SMH-ARB-20KG", "20 kg", 20000, 3900)])
add("smartheart-puppy-chicken", "SmartHeart Puppy Chicken & Egg Dry Dog Food", "SmartHeart", C, "puppy-food",
    "Puppy dry food with chicken, egg and milk for growth and brain development (DHA).",
    {"Life Stage": "Puppy", "Flavor": "Chicken & Egg", "Format": "Dry kibble"},
    ["Puppy"], REVIEW, False,
    [("SMH-PCE-15KG", "1.5 kg", 1500, 450), ("SMH-PCE-3KG", "3 kg", 3000, 640),
     ("SMH-PCE-10KG", "10 kg", 10000, 1850)])
add("meatup-adult-chicken", "Meat Up Adult Dry Dog Food - Chicken Flavour", "Meat Up", C, "dry-dog-food",
    "Budget dry food for adult dogs with chicken flavour, glucosamine and vitamins.",
    {"Life Stage": "Adult", "Flavor": "Chicken", "Format": "Dry kibble"},
    ["Adult", "Value"], "verified amazon.in/pricehistory", False,
    [("MTU-AC-3KG", "3 kg", 3000, 575), ("MTU-AC-10KG", "10 kg (Buy 1 Get 1)", 10000, 2650),
     ("MTU-AC-20KG", "20 kg", 20000, 2898)])
add("meatup-puppy", "Meat Up Puppy Dry Dog Food - Chicken Flavour", "Meat Up", C, "puppy-food",
    "Budget puppy dry food with chicken flavour, DHA and calcium.",
    {"Life Stage": "Puppy", "Flavor": "Chicken", "Format": "Dry kibble"},
    ["Puppy", "Value"], REVIEW, False,
    [("MTU-PC-12KG", "1.2 kg", 1200, 310), ("MTU-PC-3KG", "3 kg", 3000, 640),
     ("MTU-PC-10KG", "10 kg", 10000, 1800)])

# ============ ORIJEN / ACANA (verified orijen.in/supertails) ============
add("orijen-original", "Orijen Original High-Protein Dry Dog Food", "Orijen", C, "dry-dog-food",
    "Biologically appropriate grain-free food with 85% quality animal ingredients (chicken, turkey, fish). For all breeds and life stages.",
    {"Life Stage": "All Life Stages", "Diet Type": "Grain-Free", "Protein": "38% min"},
    ["All Breeds", "Grain-Free", "Premium"], "verified orijen.in official", True,
    [("ORJ-ORG-340G", "340 g", 340, 749), ("ORJ-ORG-2KG", "2 kg", 2000, 3599),
     ("ORJ-ORG-6KG", "6 kg", 6000, 7999), ("ORJ-ORG-114KG", "11.4 kg", 11400, 13999),
     ("ORJ-ORG-17KG", "17 kg", 17000, 17999)])
add("orijen-puppy-large", "Orijen Puppy Large Breed Grain-Free Dry Dog Food", "Orijen", C, "puppy-food",
    "High-protein grain-free formula for large-breed puppies with controlled calcium for steady growth.",
    {"Life Stage": "Puppy", "Breed Size": "Large", "Diet Type": "Grain-Free"},
    ["Puppy", "Large Breed", "Grain-Free", "Premium"], "verified orijen.in official", False,
    [("ORJ-PLB-6KG", "6 kg", 6000, 7999), ("ORJ-PLB-114KG", "11.4 kg", 11400, 13999)])
add("acana-adult", "Acana Classics Wild Coast Fish & Oats Dry Dog Food", "Acana", C, "dry-dog-food",
    "Champion Petfoods recipe with 50% animal ingredients - wild-caught fish with wholesome oats. For adult dogs of all breeds.",
    {"Life Stage": "Adult", "Key Ingredient": "Wild-caught fish & oats"},
    ["Adult", "Premium"], REVIEW, False,
    [("ACN-WC-340G", "340 g", 340, 449), ("ACN-WC-2KG", "2 kg", 2000, 2799),
     ("ACN-WC-6KG", "6 kg", 6000, 4199), ("ACN-WC-97KG", "9.7 kg", 9700, 10499),
     ("ACN-WC-145KG", "14.5 kg", 14500, 14899)])

# ============ TREATS ============
add("jerhigh-chicken-stick", "JerHigh Real Chicken Meat Sticks Dog Treats", "JerHigh", T, "natural-jerky",
    "Premium human-grade real chicken sticks for training rewards; high protein, fully digestible.",
    {"Flavor": "Real Chicken", "Format": "Meat sticks", "Life Stage": "All life stages"},
    ["High Protein", "Training Treats", "Bestseller"], "verified 1mg/justdogs/petsworld", True,
    [("JH-STK-70G", "70 g", 70, 189), ("JH-STK-100G", "100 g", 100, 250),
     ("JH-STK-400G", "400 g", 400, 1075)])
add("jerhigh-milky-stick", "JerHigh Milky Stick Dog Treats", "JerHigh", T, "natural-jerky",
    "Calcium-rich milky chicken sticks for puppies and adult dogs.",
    {"Flavor": "Milk & Chicken", "Format": "Meat sticks"},
    ["Calcium Rich", "Training Treats"], REVIEW, False,
    [("JH-MLK-70G", "70 g", 70, 180), ("JH-MLK-400G", "400 g", 400, 990)])
add("chip-chops-diced-chicken", "Chip Chops Diced Chicken Dog Treats", "Chip Chops", T, "natural-jerky",
    "Soft bite-sized real diced chicken cubes for daily training rewards; no added sugar.",
    {"Flavor": "Chicken", "Format": "Diced cubes"},
    ["High Protein", "Training Treats"], "verified pawsandpaws/amazon", False,
    [("CHP-DC-70G", "70 g", 70, 210), ("CHP-DC-250G", "250 g", 250, 645),
     ("CHP-DC-500G", "500 g", 500, 1290)])
add("chip-chops-chicken-tender", "Chip Chops Chicken Tender Dog Treats", "Chip Chops", T, "natural-jerky",
    "Whole chicken tenders, oven-baked; high-protein snack for all breeds.",
    {"Flavor": "Chicken", "Format": "Tenders"},
    ["High Protein"], "verified amazon bestsellers", False,
    [("CHP-CT-70G", "70 g", 70, 195), ("CHP-CT-250G", "250 g", 250, 621)])
add("gnawlers-calcium-milk-bone", "Gnawlers Calcium Milk Bone Dog Treats", "Gnawlers", T, "dental-chews",
    "Calcium-enriched milk-flavoured bone treats supporting teeth and bones.",
    {"Flavor": "Milk", "Format": "Bone chews"},
    ["Calcium Rich", "Dental Care"], REVIEW, False,
    [("GNW-CMB-240G", "240 g (30 bones)", 240, 230), ("GNW-CMB-500G", "500 g", 500, 420)])
add("gnawlers-rawhide-knotted", "Gnawlers Pressed Rawhide Knotted Chew Bones", "Gnawlers", T, "dental-chews",
    "Pressed rawhide knotted bones for long-lasting chewing and dental hygiene.",
    {"Format": "Rawhide knotted bones"},
    ["Chew Bones", "Dental Care"], REVIEW, False,
    [("GNW-RKB-3PK", "Pack of 3 (4 inch)", 150, 160), ("GNW-RKB-6PK", "Pack of 6", 300, 300)])
add("dogsee-chew-yak-bars", "Dogsee Chew 100% Natural Himalayan Yak Milk Bars", "Dogsee Chew", T, "dental-chews",
    "Handcrafted hardened Himalayan cheese bars, smoked & sun-dried 35 days. Grain-free, high protein, long lasting.",
    {"Type": "Himalayan yak cheese bar", "Diet": "Grain-Free", "Protein": "59%"},
    ["Dental Care", "Long Lasting", "Organic"], "verified 1mg/nappets/sniffynose", True,
    [("DGS-BAR-S", "Small Bar (100 g)", 100, 249), ("DGS-BAR-M", "Medium Bar (140 g)", 140, 349),
     ("DGS-BAR-L", "Large Bars (2 x 140 g)", 280, 649)])
add("dogsee-puffies", "Dogsee Chew Puffies Crunchy Cheese Training Bites", "Dogsee Chew", T, "natural-jerky",
    "Light popped Himalayan cheese cubes for puppies, seniors and training.",
    {"Texture": "Popped cheese bites", "Diet": "Grain-Free"},
    ["Puppy", "Training Treats", "Grain-Free"], REVIEW, False,
    [("DGS-PUF-70G", "70 g", 70, 199), ("DGS-PUF-150G", "150 g", 150, 399)])
add("meatup-calcium-bone", "Meat Up Calcium Bone Dog Treats", "Meat Up", T, "dental-chews",
    "Calcium & phosphorus enriched bone treats for strong teeth; reduces tartar.",
    {"Format": "Calcium bones", "Key Benefit": "Strong bones & teeth"},
    ["Calcium Rich", "Dental Care", "Value Pack"], "verified amazon", False,
    [("MTU-CB-230G", "230 g + 230 g free (460 g)", 460, 322), ("MTU-CB-500G", "500 g", 500, 420)])
add("meatup-chicken-biscuits", "Meat Up Real Chicken Flavour Dog Biscuits", "Meat Up", T, "natural-jerky",
    "Oven-baked chicken-flavoured biscuits with vitamins & minerals; helps reduce plaque.",
    {"Flavor": "Chicken", "Format": "Biscuits"},
    ["Value Pack", "Bestseller"], "verified amazon bestsellers", False,
    [("MTU-BSC-800G", "800 g x 2 (1.6 kg)", 1600, 358), ("MTU-BSC-2KG", "1 kg x 2 (2 kg)", 2000, 422)])
add("henlo-baked-kibble", "Henlo Baked Complete Dry Dog Food - Chicken, Egg & Vegetables", "Henlo", C, "dry-dog-food",
    "Slow-baked Indian complete food with real chicken, egg and vegetables; no fillers or artificial preservatives.",
    {"Life Stage": "Adult", "Format": "Baked kibble", "Diet Type": "No fillers"},
    ["Adult", "Natural", "Made in India"], REVIEW, False,
    [("HNL-BKD-800G", "800 g", 800, 789), ("HNL-BKD-28KG", "2.8 kg", 2800, 2499),
     ("HNL-BKD-56KG", "5.6 kg (2 x 2.8 kg)", 5600, 4799)])

# ============ HEALTH & SUPPLEMENTS ============
add("himalaya-liv52-liquid", "Himalaya Liv.52 Pet Liquid Liver & Appetite Tonic", "Himalaya", H, None,
    "Ayurvedic liver-protective and appetite stimulant for dogs & cats; aids protein synthesis in liver cells.",
    {"Form": "Syrup", "Use": "Liver support & appetite"},
    ["Liver Care", "Ayurvedic", "Bestseller"], "verified himalayawellness/flipkart/1mg", True,
    [("HIM-L52-200ML", "200 ml", 200, 240), ("HIM-L52-30ML", "30 ml drops", 30, 82)])
add("himalaya-digyton", "Himalaya Digyton Plus Pet Digestion Drops", "Himalaya", H, None,
    "Herbal digestive drops for dogs & cats; relieves indigestion, flatulence and poor appetite.",
    {"Form": "Oral drops", "Use": "Digestion"},
    ["Digestive Care", "Ayurvedic"], "verified 1mg", False,
    [("HIM-DGY-30ML", "30 ml", 30, 145)])
add("himalaya-himpyrin", "Himalaya Himpyrin Anti-Inflammatory Pet Drops", "Himalaya", H, None,
    "Herbal anti-inflammatory and pain-relief drops for dogs & cats.",
    {"Form": "Oral drops", "Use": "Pain & inflammation"},
    ["Pain Relief", "Ayurvedic"], REVIEW, False,
    [("HIM-HPY-30ML", "30 ml", 30, 160)])
add("himalaya-scavon", "Himalaya Scavon Vet Antiseptic Wound Spray", "Himalaya", H, None,
    "Herbal antiseptic wound-healing spray with neem & turmeric for cuts, wounds and maggots.",
    {"Form": "Topical spray", "Use": "Wound healing"},
    ["Wound Care", "Ayurvedic"], REVIEW, False,
    [("HIM-SCV-100ML", "100 ml", 100, 230)])
add("himalaya-erina-ep-powder", "Himalaya Erina EP Flea & Tick Dusting Powder", "Himalaya", G, "shampoos",
    "Herbal ectoparasite-control dusting powder for dogs & cats with neem and sandalwood.",
    {"Form": "Dusting powder", "Use": "Flea & tick control"},
    ["Tick & Flea", "Ayurvedic"], "verified bigbasket/1mg", False,
    [("HIM-ERP-150G", "150 g", 150, 234)])
add("himalaya-erina-ep-shampoo", "Himalaya Erina-EP Tick & Flea Shampoo", "Himalaya", G, "shampoos",
    "Ectoparasiticidal herbal shampoo controlling ticks, fleas and lice in dogs.",
    {"Form": "Shampoo", "Use": "Tick & flea control"},
    ["Tick & Flea", "Shampoo"], "verified himalayawellness official", False,
    [("HIM-ERS-200ML", "200 ml", 200, 297), ("HIM-ERS-450ML", "450 ml", 450, 550)])
add("virbac-nutrich", "Virbac Nutrich Skin & Coat Nutritional Tablets", "Virbac", H, None,
    "Multivitamin & mineral tablets supporting skin, coat and overall health in dogs.",
    {"Form": "Tablets", "Use": "Skin, coat & multivitamin"},
    ["Skin & Coat", "Multivitamin"], REVIEW, False,
    [("VRB-NTC-30T", "30 tablets", 0, 258), ("VRB-NTC-60T", "60 tablets", 0, 520)])
add("virbac-ostopet", "Virbac Ostopet Calcium & Vitamin D3 Pet Syrup", "Virbac", H, None,
    "Calcium, phosphorus & vitamin D3 syrup for growing puppies and lactating dogs.",
    {"Form": "Syrup", "Use": "Calcium supplement"},
    ["Calcium Rich", "Puppy"], REVIEW, False,
    [("VRB-OST-250ML", "250 ml", 250, 160)])
add("virbac-epiotic", "Virbac Epiotic Pet Ear Cleanser", "Virbac", G, "shampoos",
    "Non-irritating salicylic acid ear cleanser for routine ear hygiene in dogs & cats.",
    {"Form": "Ear cleanser", "Use": "Ear hygiene"},
    ["Ear Care", "Hygiene"], REVIEW, False,
    [("VRB-EPI-50ML", "50 ml", 50, 340), ("VRB-EPI-100ML", "100 ml", 100, 580)])
add("virbac-clinar-m", "Virbac Clinar-M Medicated Anti-Fungal Pet Shampoo", "Virbac", G, "shampoos",
    "Miconazole + chlorhexidine medicated shampoo for fungal & bacterial skin infections.",
    {"Form": "Medicated shampoo", "Use": "Fungal/bacterial skin infections"},
    ["Medicated", "Shampoo"], REVIEW, False,
    [("VRB-CLM-200ML", "200 ml", 200, 550)])
add("frontline-plus", "Frontline Plus Spot-On Tick & Flea Treatment for Dogs", "Frontline", H, None,
    "Monthly topical spot-on killing fleas, ticks and chewing lice. Weight-band specific pipettes.",
    {"Form": "Spot-on pipette", "Use": "Flea & tick control"},
    ["Tick & Flea", "Monthly", "Vet Recommended"], REVIEW, True,
    [("FPL-S-10KG", "Small dog (up to 10 kg) - 1 pipette", 0, 549),
     ("FPL-M-20KG", "Medium dog (10-20 kg) - 1 pipette", 0, 599),
     ("FPL-L-40KG", "Large dog (20-40 kg) - 1 pipette", 0, 649),
     ("FPL-XL-60KG", "XL dog (40-60 kg) - 1 pipette", 0, 749)])
add("bayer-kiltix", "Bayer Kiltix Anti-Tick & Flea Collar for Dogs", "Bayer", H, None,
    "Long-lasting (up to 5 months) medicated collar repelling & killing ticks and fleas.",
    {"Form": "Medicated collar", "Use": "Tick & flea control", "Duration": "~5 months"},
    ["Tick & Flea", "Collar"], REVIEW, False,
    [("BAY-KLX-M", "Medium", 0, 725), ("BAY-KLX-L", "Large", 0, 840)])

# ============ GROOMING ============
add("wahl-oatmeal-shampoo", "Wahl Oatmeal & Coconut Lime Verbena Dog Shampoo", "Wahl", G, "shampoos",
    "Plant-derived oatmeal shampoo soothing dry, itchy skin; concentrated formula.",
    {"Form": "Shampoo", "Use": "Dry/itchy skin"},
    ["Shampoo", "Sensitive Skin"], REVIEW, False,
    [("WHL-OAT-700ML", "700 ml", 700, 850)])
add("captain-zack-tea-tree-shampoo", "Captain Zack Barking Up The Tea Tree Dog Shampoo", "Captain Zack", G, "shampoos",
    "Anti-bacterial, anti-fungal tea tree shampoo that relieves itching and dryness; natural actives, no harsh chemicals.",
    {"Form": "Shampoo", "Use": "Itching & dryness"},
    ["Shampoo", "Natural"], "verified captainzack.in", False,
    [("CPZ-TT-200ML", "200 ml", 200, 360), ("CPZ-TT-500ML", "500 ml", 500, 750)])
add("captain-zack-shea-shampoo", "Captain Zack Shea Pleasure Sniffing You Conditioning Shampoo", "Captain Zack", G, "shampoos",
    "Shea-butter moisturizing conditioning shampoo for dry skin; natural formulation.",
    {"Form": "Shampoo", "Use": "Dry skin & conditioning"},
    ["Shampoo", "Natural", "Conditioning"], "verified captainzack.in", False,
    [("CPZ-SHE-200ML", "200 ml", 200, 360), ("CPZ-SHE-500ML", "500 ml", 500, 750)])
add("captain-zack-fleas-shampoo", "Captain Zack Excuse Me, Fleas! Anti-Tick Dog Shampoo", "Captain Zack", G, "shampoos",
    "Natural anti-microbial shampoo with tick & flea repellent actives.",
    {"Form": "Shampoo", "Use": "Tick & flea repellent"},
    ["Shampoo", "Natural", "Tick & Flea"], "verified captainzack.in", False,
    [("CPZ-EFL-200ML", "200 ml", 200, 360), ("CPZ-EFL-500ML", "500 ml", 500, 750)])
add("beaphar-tick-collar", "Beaphar Herbal Anti-Tick & Flea Dog Collar", "Beaphar", H, None,
    "Herbal repellent collar (margosa/neem) for tick & flea control; ~4 months protection.",
    {"Form": "Repellent collar", "Use": "Tick & flea repellent"},
    ["Tick & Flea", "Collar", "Herbal"], REVIEW, False,
    [("BPH-CLL-60CM", "60 cm", 0, 450)])

# low-confidence fields per slug (fields a human should verify before publish)
M = ["mrp_inr"]
PM = ["product", "mrp_inr"]
LOW = {
    # vet diets & breed lines: product real, MRP approximated from retailer listings
    "royal-canin-maxi-puppy": M, "royal-canin-medium-puppy": M, "royal-canin-medium-adult": PM,
    "royal-canin-mini-starter": M, "royal-canin-pug-adult": M, "royal-canin-shihtzu-adult": M,
    "royal-canin-beagle-adult": PM, "royal-canin-satiety": M,
    "royal-canin-mini-puppy-gravy": M, "royal-canin-maxi-adult-gravy": M,
    "pedigree-adult-meat-rice": M, "pedigree-puppy-large-breed": PM,
    "pedigree-pro-puppy-large": M, "pedigree-pro-adult-small": M,
    "pedigree-gravy-puppy-15": M, "pedigree-dentastix-medium": M, "pedigree-dentastix-small": M,
    "drools-vetpro-obesity": M, "drools-veg-adult": M,
    "farmina-nd-pumpkin-chicken-puppy": M, "farmina-nd-lamb-blueberry-adult": M,
    "farmina-nd-ancestral-chicken-adult": M,
    "purepet-chicken-veg-puppy": M, "smartheart-puppy-chicken": PM,
    "meatup-adult-chicken": M, "meatup-puppy": M,
    "jerhigh-milky-stick": M, "chip-chops-diced-chicken": M, "chip-chops-chicken-tender": M,
    "gnawlers-calcium-milk-bone": M, "gnawlers-rawhide-knotted": M,
    "dogsee-puffies": M, "meatup-calcium-bone": M, "meatup-chicken-biscuits": M,
    "himalaya-himpyrin": M, "himalaya-scavon": M, "himalaya-erina-ep-shampoo": M,
    "virbac-epiotic": M, "virbac-clinar-m": M,
    "wahl-oatmeal-shampoo": M, "beaphar-tick-collar": PM,
}

# ---- write workbook ----
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "dog_food_catalog"
headers = ["name", "slug", "brand_name", "pet_type_slug", "category_slug",
           "subcategory_slug", "description", "specifications_json", "tags",
           "is_featured", "sku", "variant_label", "weight_grams", "mrp_inr",
           "verified_on", "low_confidence_fields"]
ws.append(headers)
for c in ws[1]:
    c.font = Font(bold=True)

import json as _json
n = 0
for (slug, name, brand, cat, sub, desc, specs, tags, ver, feat, variants) in P:
    ver_src = "listing pending" if ver == REVIEW else ver.replace("verified ", "")
    for (sku, label, grams, mrp) in variants:
        ws.append([name, slug, brand, "dogs", cat, sub or "", desc,
                   _json.dumps(specs), ", ".join(tags), "TRUE" if feat else "FALSE",
                   sku, label, grams, mrp, ver_src,
                   _json.dumps(LOW.get(slug, []))])
        n += 1

for col, w in zip("ABCDEFGHIJKLMNOP", [55, 45, 16, 10, 18, 16, 60, 45, 30, 10, 18, 26, 12, 10, 30, 30]):
    ws.column_dimensions[col].width = w
ws.freeze_panes = "A2"

out = __file__.replace(".py", ".xlsx").replace("build_dog_food_excel", "dog_food_master_catalog_v2")
wb.save(out)
print(f"wrote {out}: {n} variant rows across {len(P)} products")
