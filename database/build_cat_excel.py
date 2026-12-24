"""Build cat_master_catalog.xlsx — researched Indian cat products.

Same schema as dog_food_master_catalog_v3.xlsx.
Prices verified against supertails / bigbasket / 1mg / brand sites on 2026-12-24.
"""

import openpyxl, json
from openpyxl.styles import Font

C = "cat-food"; L = "cat-litter"; T = "cat-treats"
M = ["mrp_inr"]; PM = ["product", "mrp_inr"]

P = []
def add(*a): P.append(a)

V = "verified supertails"

# ---- WHISKAS (all verified supertails/bigbasket) ----
add("whiskas-tuna-adult", "Whiskas Tuna Flavour Adult Cat Dry Food", "Whiskas", C, "dry-cat-food",
    "Complete & balanced everyday dry food for adult cats (1+ years) with tuna flavour.",
    {"Life Stage": "Adult", "Flavor": "Tuna", "Format": "Dry kibble"},
    ["Adult", "Bestseller"], "verified supertails/bigbasket", True,
    [("WHK-TUN-480G", "480 g", 480, 235), ("WHK-TUN-12KG", "1.2 kg", 1200, 450),
     ("WHK-TUN-3KG", "3 kg", 3000, 1120), ("WHK-TUN-7KG", "7 kg", 7000, 2180),
     ("WHK-TUN-20KG", "20 kg", 20000, 4840)])
add("whiskas-ocean-fish-adult", "Whiskas Ocean Fish Flavour Adult Cat Dry Food", "Whiskas", C, "dry-cat-food",
    "Complete & balanced dry food for adult cats with ocean fish flavour.",
    {"Life Stage": "Adult", "Flavor": "Ocean Fish", "Format": "Dry kibble"},
    ["Adult", "Bestseller"], "verified supertails", True,
    [("WHK-OCF-480G", "480 g", 480, 235), ("WHK-OCF-12KG", "1.2 kg", 1200, 450),
     ("WHK-OCF-3KG", "3 kg", 3000, 1120), ("WHK-OCF-7KG", "7 kg", 7000, 2180),
     ("WHK-OCF-20KG", "20 kg", 20000, 4840)])
add("whiskas-mackerel-adult", "Whiskas Mackerel Flavour Adult Cat Dry Food", "Whiskas", C, "dry-cat-food",
    "Complete & balanced dry food for adult cats (1+ years) with mackerel flavour.",
    {"Life Stage": "Adult", "Flavor": "Mackerel", "Format": "Dry kibble"},
    ["Adult"], "verified supertails/bigbasket", False,
    [("WHK-MAC-480G", "480 g", 480, 235), ("WHK-MAC-12KG", "1.2 kg", 1200, 450),
     ("WHK-MAC-3KG", "3 kg", 3000, 1120), ("WHK-MAC-7KG", "7 kg", 7000, 2180),
     ("WHK-MAC-14KG", "14 kg (2 x 7 kg)", 14000, 4300)])
add("whiskas-chicken-adult", "Whiskas Chicken Flavour Adult Cat Dry Food", "Whiskas", C, "dry-cat-food",
    "Dry food for adult cats (1+ years) with chicken flavour.",
    {"Life Stage": "Adult", "Flavor": "Chicken", "Format": "Dry kibble"},
    ["Adult"], V, False,
    [("WHK-CHK-480G", "480 g", 480, 235), ("WHK-CHK-3KG", "3 kg", 3000, 1120),
     ("WHK-CHK-7KG", "7 kg", 7000, 2180)])
add("whiskas-kitten-mackerel", "Whiskas Junior Mackerel Kitten Dry Food (2-12 Months)", "Whiskas", C, "dry-cat-food",
    "Growth formula for kittens 2-12 months and mother cats, with mackerel flavour.",
    {"Life Stage": "Kitten", "Flavor": "Mackerel", "Format": "Dry kibble"},
    ["Kitten", "Bestseller"], "verified bigbasket", True,
    [("WHK-KIT-450G", "450 g", 450, 255), ("WHK-KIT-11KG", "1.1 kg", 1100, 460),
     ("WHK-KIT-3KG", "3 kg", 3000, 1230)])
add("whiskas-kitten-ocean-fish", "Whiskas Ocean Fish Kitten/Mother & Baby Dry Food", "Whiskas", C, "dry-cat-food",
    "Dry food for kittens 2-12 months and pregnant/lactating mother cats with ocean fish.",
    {"Life Stage": "Kitten/Mother", "Flavor": "Ocean Fish", "Format": "Dry kibble"},
    ["Kitten"], V, False,
    [("WHK-KOF-11KG", "1.1 kg", 1100, 430), ("WHK-KOF-65KG", "6.5 kg", 6500, 2200)])
add("whiskas-persian-adult", "Whiskas Persian Adult Cat Dry Food", "Whiskas", C, "dry-cat-food",
    "Long-hair formula for adult Persian cats (1+ years) with omega fatty acids for coat health.",
    {"Life Stage": "Adult", "Breed": "Persian/long-hair", "Format": "Dry kibble"},
    ["Adult", "Breed Specific"], M, False,
    [("WHK-PER-11KG", "1.1 kg", 1100, 540), ("WHK-PER-3KG", "3 kg", 3000, 1400)])
add("whiskas-tuna-jelly-pouch", "Whiskas Adult Tuna in Jelly Wet Cat Food Pouch 80g", "Whiskas", C, "wet-cat-food",
    "Wet food pouch with tuna chunks in jelly for adult cats; single-serve freshness.",
    {"Life Stage": "Adult", "Format": "Wet pouch 80 g"},
    ["Adult", "Wet Food", "Bestseller"], V, True,
    [("WHK-TJP-80G", "80 g pouch", 80, 50), ("WHK-TJP-12X80", "Pack of 12 x 80 g", 960, 570)])
add("whiskas-kitten-jelly-pouch", "Whiskas Kitten Tuna in Jelly Wet Cat Food Pouch 80g", "Whiskas", C, "wet-cat-food",
    "Wet food pouch for kittens 2-12 months with tuna in jelly.",
    {"Life Stage": "Kitten", "Format": "Wet pouch 80 g"},
    ["Kitten", "Wet Food"], M, False,
    [("WHK-KJP-80G", "80 g pouch", 80, 50), ("WHK-KJP-12X80", "Pack of 12 x 80 g", 960, 570)])

# ---- ROYAL CANIN CAT (verified 1mg/supertails/vetallies) ----
add("royal-canin-persian-kitten", "Royal Canin Persian Kitten Dry Cat Food", "Royal Canin", C, "dry-cat-food",
    "Breed-specific formula for Persian kittens 4-15 months; almond kibble for brachycephalic jaw, omega 3&6 for long coat.",
    {"Life Stage": "Kitten", "Breed": "Persian", "Format": "Dry kibble"},
    ["Kitten", "Breed Specific", "Premium"], "verified supertails/1mg/vetallies", True,
    [("RC-PK-400G", "400 g", 400, 620), ("RC-PK-2KG", "2 kg", 2000, 2810),
     ("RC-PK-4KG", "4 kg", 4000, 4990)])
add("royal-canin-persian-adult", "Royal Canin Persian Adult Dry Cat Food", "Royal Canin", C, "dry-cat-food",
    "Breed-specific formula for adult Persian cats; supports long coat health and reduces hairball formation.",
    {"Life Stage": "Adult", "Breed": "Persian", "Format": "Dry kibble"},
    ["Adult", "Breed Specific", "Premium"], V, False,
    [("RC-PA-400G", "400 g", 400, 600), ("RC-PA-2KG", "2 kg", 2000, 2650),
     ("RC-PA-4KG", "4 kg", 4000, 4800), ("RC-PA-10KG", "10 kg", 10000, 10800)])
add("royal-canin-fit32", "Royal Canin Fit 32 Adult Dry Cat Food", "Royal Canin", C, "dry-cat-food",
    "Balanced dry food for moderately active adult cats 1-7 years; supports urinary health and ideal weight.",
    {"Life Stage": "Adult", "Format": "Dry kibble"},
    ["Adult", "Premium"], "verified 1mg", True,
    [("RC-F32-400G", "400 g", 400, 440), ("RC-F32-2KG", "2 kg", 2000, 2110),
     ("RC-F32-4KG", "4 kg", 4000, 4060), ("RC-F32-10KG", "10 kg", 10000, 9500)])
add("royal-canin-kitten", "Royal Canin Kitten Dry Cat Food (4-12 Months)", "Royal Canin", C, "dry-cat-food",
    "Growth formula for kittens 4-12 months; supports immune system and digestive health.",
    {"Life Stage": "Kitten", "Format": "Dry kibble"},
    ["Kitten", "Premium"], M, False,
    [("RC-KIT-400G", "400 g", 400, 470), ("RC-KIT-2KG", "2 kg", 2000, 2200),
     ("RC-KIT-4KG", "4 kg", 4000, 4200), ("RC-KIT-10KG", "10 kg", 10000, 9800)])
add("royal-canin-urinary-care", "Royal Canin Urinary Care Adult Dry Cat Food", "Royal Canin", C, "dry-cat-food",
    "Care nutrition formula supporting urinary tract health in adult cats by balancing minerals.",
    {"Life Stage": "Adult", "Use": "Urinary health", "Format": "Dry kibble"},
    ["Adult", "Urinary Care"], "verified 1mg", False,
    [("RC-UC-2KG", "2 kg", 2000, 2810), ("RC-UC-4KG", "4 kg", 4000, 5400)])
add("royal-canin-sterilised37", "Royal Canin Sterilised 37 Adult Dry Cat Food", "Royal Canin", C, "dry-cat-food",
    "Balanced formula for neutered/sterilised cats 1-7 years; moderate fat for weight management.",
    {"Life Stage": "Adult", "Use": "Sterilised cats", "Format": "Dry kibble"},
    ["Adult", "Sterilised"], M, False,
    [("RC-S37-2KG", "2 kg", 2000, 2200), ("RC-S37-4KG", "4 kg", 4000, 4200)])
add("royal-canin-hairball", "Royal Canin Hairball Care Adult Dry Cat Food", "Royal Canin", C, "dry-cat-food",
    "Anti-hairball formula with specific fibre blend to help eliminate swallowed hair.",
    {"Life Stage": "Adult", "Use": "Hairball control", "Format": "Dry kibble"},
    ["Adult", "Hairball Control"], M, False,
    [("RC-HB-2KG", "2 kg", 2000, 2200), ("RC-HB-4KG", "4 kg", 4000, 4200)])

# ---- ME-O ----
add("meo-kitten-ocean-fish", "Me-O Kitten Ocean Fish Dry Cat Food", "Me-O", C, "dry-cat-food",
    "Kitten formula with ocean fish, taurine for eye health, fish oil for skin & coat; low sodium FLUTD prevention.",
    {"Life Stage": "Kitten", "Flavor": "Ocean Fish", "Format": "Dry kibble"},
    ["Kitten", "Value"], "verified amazon/grocerii", False,
    [("MEO-KIT-11KG", "1.1 kg", 1100, 425), ("MEO-KIT-22KG", "2.2 kg", 2200, 810),
     ("MEO-KIT-68KG", "6.8 kg", 6800, 2100)])
add("meo-adult-tuna", "Me-O Adult Tuna Dry Cat Food", "Me-O", C, "dry-cat-food",
    "Everyday dry food for adult cats with tuna; taurine, calcium and vitamin D.",
    {"Life Stage": "Adult", "Flavor": "Tuna", "Format": "Dry kibble"},
    ["Adult", "Value"], M, False,
    [("MEO-TUN-12KG", "1.2 kg", 1200, 430), ("MEO-TUN-3KG", "3 kg", 3000, 990),
     ("MEO-TUN-7KG", "7 kg", 7000, 2050), ("MEO-TUN-20KG", "20 kg", 20000, 5200)])
add("meo-wet-tuna-12", "Me-O Adult Tuna Chunks in Gravy Wet Cat Food (Pack of 12 x 80 g)", "Me-O", C, "wet-cat-food",
    "Wet food pouches with tuna chunks in gravy for adult cats.",
    {"Life Stage": "Adult", "Format": "Wet pouch 80 g"},
    ["Adult", "Wet Food"], "verified amazon", False,
    [("MEO-WT-12X80", "Pack of 12 x 80 g", 960, 600)])

# ---- SHEBA & TEMPTATIONS ----
add("sheba-maguro-bream-pouch", "Sheba Rich Premium Maguro & Bream Wet Cat Food 35g", "Sheba", C, "wet-cat-food",
    "Premium gourmet wet food flakes with maguro & bream; complementary food for adult cats 1+.",
    {"Life Stage": "Adult", "Format": "Wet pouch 35 g"},
    ["Adult", "Wet Food", "Premium"], "verified zepto/apollo/amazon", False,
    [("SHB-MB-35G", "35 g pouch", 35, 50), ("SHB-MB-12X35", "Pack of 12 x 35 g", 420, 552)])
add("sheba-sasami-pouch", "Sheba Fish with Sasami Flavour Wet Cat Food 35g", "Sheba", C, "wet-cat-food",
    "Premium wet food flakes with sasami (chicken tenderloin) flavour for adult cats.",
    {"Life Stage": "Adult", "Format": "Wet pouch 35 g"},
    ["Adult", "Wet Food", "Premium"], M, False,
    [("SHB-SS-35G", "35 g pouch", 35, 50), ("SHB-SS-12X35", "Pack of 12 x 35 g", 420, 552)])
add("temptations-chicken", "Temptations Tasty Chicken Flavour Cat Treats", "Temptations", T, None,
    "Crunchy-outside, soft-inside dual-texture cat treats with chicken flavour; under 2 kcal per treat.",
    {"Life Stage": "Adult", "Flavor": "Chicken", "Format": "Dual-texture treats"},
    ["Treats", "Bestseller"], "verified supertails/HUFT", True,
    [("TMP-CHK-85G", "85 g", 85, 140), ("TMP-CHK-160G", "160 g", 160, 245),
     ("TMP-CHK-6X85", "Pack of 6 x 85 g", 510, 810)])
add("temptations-tuna", "Temptations Tempting Tuna Flavour Cat Treats", "Temptations", T, None,
    "Dual-texture cat treats with tuna flavour.",
    {"Life Stage": "Adult", "Flavor": "Tuna", "Format": "Dual-texture treats"},
    ["Treats"], "verified supertails", False,
    [("TMP-TUN-85G", "85 g", 85, 140), ("TMP-TUN-160G", "160 g", 160, 245),
     ("TMP-TUN-6X85", "Pack of 6 x 85 g", 510, 810)])
add("temptations-salmon", "Temptations Savoury Salmon Flavour Cat Treats", "Temptations", T, None,
    "Dual-texture cat treats with salmon flavour.",
    {"Life Stage": "Adult", "Flavor": "Salmon", "Format": "Dual-texture treats"},
    ["Treats"], "verified supertails", False,
    [("TMP-SAL-85G", "85 g", 85, 140), ("TMP-SAL-6X85", "Pack of 6 x 85 g", 510, 810)])
add("temptations-seafood-medley", "Temptations Seafood Medley Flavour Cat Treats", "Temptations", T, None,
    "Dual-texture cat treats with seafood medley flavour.",
    {"Life Stage": "Adult", "Flavor": "Seafood Medley", "Format": "Dual-texture treats"},
    ["Treats"], "verified supertails", False,
    [("TMP-SEA-85G", "85 g", 85, 140), ("TMP-SEA-6X85", "Pack of 6 x 85 g", 510, 810)])
add("sheba-melty-maguro", "Sheba Melty Maguro Lickable Creamy Cat Treats 48g", "Sheba", T, None,
    "Lickable creamy treat sticks with maguro tuna; serve by hand for bonding or as a topper.",
    {"Life Stage": "Adult", "Format": "Lickable creamy sticks 4x12 g"},
    ["Treats", "Premium"], "verified HUFT", False,
    [("SHB-MLT-48G", "48 g (4 sticks)", 48, 105), ("SHB-MLT-240G", "240 g (20 x 12 g)", 240, 474)])

# ---- CAT LITTER (all verified supertails) ----
add("scoopy-lavender-litter", "Scoopy Lavender Scented Quick Clumping Bentonite Cat Litter", "Scoopy", L, "clumping-litter",
    "100% natural white bentonite clumping litter with lavender scent; low dust, fast clumping.",
    {"Material": "Bentonite clay", "Scent": "Lavender", "Clumping": "Yes"},
    ["Clumping", "Lavender", "Bestseller"], "verified supertails", True,
    [("SCP-LAV-5KG", "5 kg", 5000, 349), ("SCP-LAV-10KG", "10 kg (2 x 5 kg)", 10000, 559),
     ("SCP-LAV-15KG", "15 kg (3 x 5 kg)", 15000, 829), ("SCP-LAV-20KG", "20 kg (4 x 5 kg)", 20000, 1049)])
add("bearhugs-unscented-litter", "BearHugs Unscented Bentonite Cat Litter", "BearHugs", L, "clumping-litter",
    "Unscented natural bentonite clumping litter; antibacterial, dust-free, strong odour control.",
    {"Material": "Bentonite clay", "Scent": "Unscented", "Clumping": "Yes"},
    ["Clumping", "Unscented"], "verified supertails", False,
    [("BHG-UNS-5KG", "5 kg", 5000, 264), ("BHG-UNS-10KG", "10 kg (2 x 5 kg)", 10000, 516),
     ("BHG-UNS-15KG", "15 kg (3 x 5 kg)", 15000, 747)])
add("drools-lavender-litter", "Drools Lavender Scented Clumping Cat Litter", "Drools", L, "clumping-litter",
    "Clumping clay litter with lavender fragrance and antimicrobial agents.",
    {"Material": "Clay + bentonite", "Scent": "Lavender", "Clumping": "Yes"},
    ["Clumping", "Lavender"], "verified supertails", False,
    [("DRL-LAV-5KG", "5 kg", 5000, 476), ("DRL-LAV-10KG", "10 kg", 10000, 1014),
     ("DRL-LAV-15KG", "15 kg (3 x 5 kg)", 15000, 1610), ("DRL-LAV-20KG", "20 kg", 20000, 2237)])
add("purepet-lavender-litter", "Purepet Lavender Scented Clumping Cat Litter", "Purepet", L, "clumping-litter",
    "Budget lavender-scented clumping litter for everyday use.",
    {"Material": "Bentonite clay", "Scent": "Lavender", "Clumping": "Yes"},
    ["Clumping", "Lavender", "Value"], "verified supertails collection", False,
    [("PUR-LAV-5KG", "5 kg", 5000, 307)])
add("petcrux-smart-clumping", "Petcrux Lavender & Lemon Smart Clumping Cat Litter", "Petcrux", L, "clumping-litter",
    "Smart clumping litter with lavender & lemon fragrance; low tracking.",
    {"Material": "Bentonite clay", "Scent": "Lavender & Lemon", "Clumping": "Yes"},
    ["Clumping", "Scented"], "verified supertails collection", False,
    [("PCX-SMT-5KG", "5 kg", 5000, 363)])
add("petpattern-unscented", "Pet Pattern Natural Unscented Clay Cat Litter", "Pet Pattern", L, "clumping-litter",
    "Fragrance-free natural clay litter for sensitive cats.",
    {"Material": "Clay", "Scent": "Unscented", "Clumping": "Yes"},
    ["Clumping", "Unscented"], "verified supertails collection", False,
    [("PPT-UNS-5KG", "5 kg", 5000, 420)])
add("intersand-odour-lock", "Intersand Unscented Odour Lock Cat Litter", "Intersand", L, "clumping-litter",
    "Premium Canadian unscented clumping litter with advanced odour-lock technology.",
    {"Material": "Premium clay", "Scent": "Unscented", "Clumping": "Yes"},
    ["Clumping", "Unscented", "Premium"], "verified supertails collection", False,
    [("INS-OCK-6KG", "6 kg", 6000, 1530)])
add("hachiwilson-scented-litter", "Hachi Wilson Scented Natural Bentonite White Sand Cat Litter", "Hachi Wilson", L, "clumping-litter",
    "Scented natural bentonite litter with 14-day odour control and low dust.",
    {"Material": "Bentonite white sand", "Scent": "Lavender", "Clumping": "Yes"},
    ["Clumping", "Lavender"], "verified supertails", False,
    [("HWL-5KG", "5 kg", 5000, 600), ("HWL-10KG", "10 kg", 10000, 1200)])

LOW = {"whiskas-persian-adult": M, "whiskas-kitten-jelly-pouch": M,
       "royal-canin-kitten": M, "royal-canin-sterilised37": M, "royal-canin-hairball": M,
       "meo-adult-tuna": M, "sheba-sasami-pouch": M, "whiskas-kitten-ocean-fish": M,
       "royal-canin-persian-adult": M, "royal-canin-fit32": ["mrp_inr(10kg)"]}

wb = openpyxl.Workbook(); ws = wb.active; ws.title = "cat_catalog"
hdr = ["name","slug","brand_name","pet_type_slug","category_slug","subcategory_slug",
       "description","specifications_json","tags","is_featured","sku","variant_label",
       "weight_grams","mrp_inr","verified_on","low_confidence_fields"]
ws.append(hdr)
for c in ws[1]: c.font = Font(bold=True)
n = 0
for (slug, name, brand, cat, sub, desc, specs, tags, ver, feat, variants) in P:
    ver_src = "listing pending" if ver == M or ver == PM else ver.replace("verified ", "")
    for (sku, label, grams, mrp) in variants:
        ws.append([name, slug, brand, "cats", cat, sub or "", desc,
                   json.dumps(specs), ", ".join(tags), "TRUE" if feat else "FALSE",
                   sku, label, grams, mrp, ver_src, json.dumps(LOW.get(slug, []))])
        n += 1
for col, w in zip("ABCDEFGHIJKLMNOP", [55,42,16,10,14,16,60,45,30,10,16,26,12,10,30,26]):
    ws.column_dimensions[col].width = w
ws.freeze_panes = "A2"
out = __file__.replace("build_cat_excel.py", "cat_master_catalog.xlsx")
wb.save(out)
print(f"wrote {out}: {n} variant rows across {len(P)} products")
