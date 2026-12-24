"""Build other_pets_master_catalog.xlsx — birds, fish, small pets.

Prices verified against supertails product pages & amazon.in on 2026-12-24.
Same column schema as dog_food_master_catalog_v3.xlsx.
"""

import openpyxl, json
from openpyxl.styles import Font

BF = "bird-food"; FF = "fish-food"; AC = "aquarium-care"
SF = "small-pet-food"; SC = "small-pet-care"
M = ["mrp_inr"]
P = []
def add(pet, *a): P.append((pet,) + a)

# ---- BIRDS (bird-food) ----
add("birds","vitapol-economic-budgies","Vitapol Economic Food for Budgies","Vitapol",BF,None,
    "Complete everyday seed mix for budgerigars (millets, canary seed, oats). Imported from Poland.",
    {"Bird Type":"Budgie","Format":"Seed mix"},["Budgie","Seed Mix","Bestseller"],
    "verified supertails",True,
    [("VTP-EBD-12KG","1.2 kg",1200,575)])
add("birds","vitapol-karmeo-budgies","Vitapol Karmeo Food for Budgies","Vitapol",BF,None,
    "Complete mix for budgies with fruits, vegetables (strawberry, apple, carrot) and vitamin-coated granules.",
    {"Bird Type":"Budgie","Format":"Seed + fruit mix"},["Budgie","Premium"],
    "verified supertails",False,
    [("VTP-KBD-500G","500 g",500,289)])
add("birds","vitapol-karmeo-lovebirds","Vitapol Karmeo Premium Complete Lovebird Food","Vitapol",BF,None,
    "Complete food mix formulated for lovebirds with seeds, fruits and vitamin granules.",
    {"Bird Type":"Lovebird","Format":"Seed + fruit mix"},["Lovebird","Premium"],
    "verified supertails collection",False,
    [("VTP-KLV-500G","500 g",500,332)])
add("birds","versele-laga-prestige-budgies","Versele Laga Prestige Budgies Food","Versele Laga",BF,None,
    "Premium Belgian seed mixture enriched with vitamins, amino acids and minerals for budgerigars.",
    {"Bird Type":"Budgie","Format":"Enriched seed mix"},["Budgie","Premium"],
    "verified supertails",False,
    [("VLG-PBD-1KG","1 kg",1000,585)])
add("birds","versele-laga-prestige-parrots","Versele Laga Prestige Food for Parrots","Versele Laga",BF,None,
    "Premium seed mixture for parrots and large parakeets with VAM granules.",
    {"Bird Type":"Parrot","Format":"Enriched seed mix"},["Parrot","Premium"],
    "verified supertails collection",False,
    [("VLG-PPR-1KG","1 kg",1000,769),("VLG-PPR-3KG","3 kg",3000,2160)])
add("birds","boltz-mix-seeds-budgies","Boltz Mix Seeds Budgies Bird Food","Boltz",BF,None,
    "Value seed mix for budgerigars.",
    {"Bird Type":"Budgie","Format":"Seed mix"},["Budgie","Value"],
    "verified supertails collection",False,
    [("BLT-BDG-12KG","1.2 kg",1200,440)])
add("birds","boltz-cockatiel-lovebird","Boltz Cockatiel & Lovebird Bird Food","Boltz",BF,None,
    "Seed mix for cockatiels and lovebirds.",
    {"Bird Type":"Cockatiel/Lovebird","Format":"Seed mix"},["Cockatiel","Lovebird","Value"],
    "verified supertails collection",False,
    [("BLT-CTL-12KG","1.2 kg",1200,399)])
add("birds","zupreem-fruitblend-parrots","ZuPreem FruitBlend Bird Food for Parrots & Conures","ZuPreem",BF,None,
    "Premium pelleted diet with natural fruit flavours for parrots and conures.",
    {"Bird Type":"Parrot/Conure","Format":"Pellets"},["Parrot","Pellets","Premium"],
    "verified supertails collection",False,
    [("ZPR-FB-200G","200 g",200,406)])
add("birds","vitapol-smakers-budgie","Vitapol Smakers Treat Sticks for Budgies","Vitapol",BF,None,
    "Snack stick treat for budgies with seeds and honey.",
    {"Bird Type":"Budgie","Format":"Treat stick"},["Budgie","Treat"],
    "verified supertails collection",False,
    [("VTP-SMK-90G","90 g (2 sticks)",90,246)])

# ---- FISH (fish-food) ----
add("fish","tetra-tetramin-flakes","Tetra TetraMin Complete Tropical Fish Flakes","Tetra",FF,None,
    "Biologically balanced staple flake food for all ornamental tropical fish; prebiotics, colour-enhancing.",
    {"Fish Type":"Tropical fish","Format":"Flakes"},["Flakes","Tropical","Premium"],
    "verified supertails",True,
    [("TTR-TM-20G","20 g",20,275),("TTR-TM-52G","52 g",52,660)])
add("fish","taiyo-tropical-flakes","Taiyo Tropical Flakes Fish Food","Taiyo",FF,None,
    "Daily protein-rich flakes for tetras, barbs, gouramis and small cichlids; multi-vitamin + lecithin.",
    {"Fish Type":"Tropical fish","Format":"Flakes"},["Flakes","Value","Bestseller"],
    "verified amazon/petsnpets",False,
    [("TYO-TF-25G","25 g",25,125),("TYO-TF-50G","50 g",50,170),("TYO-TF-100G","100 g",100,325)])
add("fish","taiyo-bits-complete","Taiyo Bits Complete Fish Food","Taiyo",FF,None,
    "Slow-sinking complete bits for mid-water and bottom feeding fish; beta-glucan immunity boost.",
    {"Fish Type":"All tropical","Format":"Slow-sink bits"},["Bottom Feeder"],
    "verified amazon",False,
    [("TYO-BIT-70G","70 g",70,210)])
add("fish","taiyo-special-pellets","Taiyo Special Pellet Fish Food","Taiyo",FF,None,
    "Floating pellet staple diet for tropical fish and goldfish; spirulina colour enhancer, low water pollution.",
    {"Fish Type":"Tropical/Goldfish","Format":"Floating pellets 1.2mm"},["Pellets","Value"],
    "verified amazon",False,
    [("TYO-SPL-1KG","1 kg",1000,350)])
add("fish","optimum-fish-pellets","Optimum Fish Food Floating Pellets","Optimum",FF,None,
    "Everyday floating pellets for aquarium fish.",
    {"Fish Type":"All aquarium fish","Format":"Floating pellets"},["Pellets","Value"],
    "listing pending",False,
    [("OPT-FP-100G","100 g",100,120),("OPT-FP-500G","500 g",500,380)])
add("fish","tetra-goldfish-flakes","Tetra Goldfish Flakes","Tetra",FF,None,
    "Complete flake diet formulated for goldfish; supports colour and vitality.",
    {"Fish Type":"Goldfish","Format":"Flakes"},["Flakes","Goldfish"],
    "listing pending",False,
    [("TTR-GF-20G","20 g",20,275),("TTR-GF-52G","52 g",52,620)])

# ---- SMALL PETS ----
add("small-pets","vitapol-economic-rabbit","Vitapol Economic Food for Rabbits","Vitapol",SF,None,
    "Complete everyday pellet-and-seed mix for rabbits, imported from Poland.",
    {"Pet":"Rabbit","Format":"Pellet + seed mix"},["Rabbit","Bestseller"],
    "verified supertails",True,
    [("VTP-ERB-12KG","1.2 kg",1200,569)])
add("small-pets","vitapol-economic-hamster","Vitapol Economic Food for Hamsters","Vitapol",SF,None,
    "Complete seed and grain mix formulated for hamsters.",
    {"Pet":"Hamster","Format":"Seed mix"},["Hamster"],
    "verified supertails",False,
    [("VTP-EHM-400G","400 g",400,275),("VTP-EHM-12KG","1.2 kg",1200,550)])
add("small-pets","vitapol-economic-guineapig","Vitapol Economic Food for Guinea Pigs","Vitapol",SF,None,
    "Complete daily mix for guinea pigs with added vitamin C support.",
    {"Pet":"Guinea Pig","Format":"Seed mix"},["Guinea Pig"],
    "verified supertails",False,
    [("VTP-EGP-12KG","1.2 kg",1200,590)])
add("small-pets","vitapol-karmeo-guineapig","Vitapol Karmeo Premium Food for Guinea Pigs","Vitapol",SF,None,
    "Premium mix for guinea pigs with fruits, vegetables and vitamin granules.",
    {"Pet":"Guinea Pig","Format":"Premium mix"},["Guinea Pig","Premium"],
    "verified supertails",False,
    [("VTP-KGP-400G","400 g",400,289)])
add("small-pets","vitapol-karmeo-hamster","Vitapol Karmeo Premium Hamster Food","Vitapol",SF,None,
    "Premium hamster mix with dried vegetables, nuts and vitamin granules.",
    {"Pet":"Hamster","Format":"Premium mix"},["Hamster","Premium"],
    "verified supertails",False,
    [("VTP-KHM-400G","400 g",400,275)])

LOW = {"optimum-fish-pellets":["product","mrp_inr"],"tetra-goldfish-flakes":["product","mrp_inr"],
       "taiyo-special-pellets":M}

wb = openpyxl.Workbook(); ws = wb.active; ws.title = "other_pets_catalog"
hdr = ["name","slug","brand_name","pet_type_slug","category_slug","subcategory_slug",
       "description","specifications_json","tags","is_featured","sku","variant_label",
       "weight_grams","mrp_inr","verified_on","low_confidence_fields"]
ws.append(hdr)
for c in ws[1]: c.font = Font(bold=True)
n = 0
for (pet, slug, name, brand, cat, sub, desc, specs, tags, ver, feat, variants) in P:
    ver_src = "listing pending" if ver == "listing pending" else ver.replace("verified ","")
    for (sku, label, grams, mrp) in variants:
        ws.append([name, slug, brand, pet, cat, sub or "", desc,
                   json.dumps(specs), ", ".join(tags), "TRUE" if feat else "FALSE",
                   sku, label, grams, mrp, ver_src, json.dumps(LOW.get(slug, []))])
        n += 1
for col, w in zip("ABCDEFGHIJKLMNOP", [55,42,16,12,16,16,60,40,30,10,16,22,12,10,30,26]):
    ws.column_dimensions[col].width = w
ws.freeze_panes = "A2"
out = __file__.replace("build_other_pets_excel.py", "other_pets_master_catalog.xlsx")
wb.save(out)
print(f"wrote {out}: {n} rows across {len(P)} products")
