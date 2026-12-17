import os
import json
import random
import psycopg

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://pawbazaar:pawbazaar_dev_password@localhost:5432/pawbazaar",
)

MEGA_BRANDS = [
    ("Heads Up For Tails", "huft"),
    ("Dogsee Chew", "dogsee-chew"),
    ("Temptations", "temptations"),
    ("Meowsi", "meowsi"),
    ("Meat Up", "meat-up"),
    ("Goodies", "goodies"),
    ("Chip Chops", "chip-chops"),
    ("Henlo", "henlo"),
    ("Bark Out Loud", "bark-out-loud"),
    ("GiGwi", "gigwi"),
    ("Chuckit!", "chuckit"),
    ("Fofos", "fofos"),
    ("Wahl", "wahl"),
    ("Beaphar", "beaphar"),
    ("Pets Empire", "pets-empire"),
    ("Jainsons", "jainsons"),
    ("Vitapol", "vitapol"),
    ("Optimum", "optimum"),
]

# (slug, name, brand_slug, pet_slug, cat_slug, desc, image_url, tags, is_featured, specs, variants)
MEGA_PRODUCTS = [
    # ===================== DOG TREATS, CHEWS & BONES (22) =====================
    (
        "huft-yakies-himalayan-chew-bone",
        "HUFT Yakies 100% Natural Himalayan Yak Milk Chew Bone",
        "huft", "dogs", "dog-treats",
        "100% vegetarian, gluten-free hardened Himalayan yak & cow milk chew bone that lasts for hours, promotes dental hygiene, and keeps dogs happily occupied.",
        "/images/prod-dog-treats.jpg", ["Dental Care", "Organic", "Bestseller", "Long Lasting"], True,
        {"Type": "Himalayan Yak Chew Bone", "Diet": "100% Vegetarian & Gluten-Free", "Origin": "India"},
        [("HUFT-YK-S", "Small (25g)", 25, 129), ("HUFT-YK-M", "Medium (60g)", 60, 219), ("HUFT-YK-L", "Large (90g)", 90, 269), ("HUFT-YK-XL", "XL (110g)", 110, 299)],
    ),
    (
        "dogsee-chew-himalayan-yak-milk-bars",
        "Dogsee Chew 100% Natural Himalayan Yak Milk Dental Bars",
        "dogsee-chew", "dogs", "dog-treats",
        "Handcrafted Himalayan cheese bars smoked and sun-dried for 35 days; grain-free, rich in protein and calcium for plaque control and fresher breath.",
        "/images/prod-dog-treats.jpg", ["Dental Care", "Grain-Free", "Bestseller"], True,
        {"Type": "Hard Cheese Dental Bar", "Protein": "59% Crude Protein", "Preservatives": "Zero"},
        [("DGS-BAR-70G", "Small Bar (70g)", 70, 199), ("DGS-BAR-140G", "Medium Bar (140g)", 140, 349), ("DGS-BAR-280G", "Large Pack (2 x 140g)", 280, 649)],
    ),
    (
        "dogsee-chew-puffies-cheese-bites",
        "Dogsee Chew Puffies Crunchy Himalayan Cheese Training Bites",
        "dogsee-chew", "dogs", "dog-treats",
        "Light, airy, human-grade popped Himalayan cheese cubes ideal for puppies, senior dogs, and fast-paced obedience training.",
        "/images/prod-dog-treats.jpg", ["Puppy", "Adult", "Training Treats", "Grain-Free"], False,
        {"Texture": "Crunchy Popped Cheese", "Diet": "Vegetarian & Grain-Free"},
        [("DGS-PUF-70G", "70g Pouch", 70, 199), ("DGS-PUF-150G", "150g Value Pouch", 150, 399)],
    ),
    (
        "dogsee-chew-turmeric-mini-pops",
        "Dogsee Chew Turmeric Mini Pops Immunity Dog Treats",
        "dogsee-chew", "dogs", "dog-treats",
        "Bite-sized Himalayan cheese pops infused with natural Indian turmeric for anti-inflammatory joint and immunity support.",
        "/images/prod-dog-treats.jpg", ["Organic", "Immunity", "Training Treats"], False,
        {"Key Ingredient": "Himalayan Cheese & Turmeric", "Life Stage": "All Life Stages"},
        [("DGS-TRM-70G", "70g Pouch", 70, 215)],
    ),
    (
        "chip-chops-diced-chicken-treats",
        "Chip Chops Real Diced Chicken Soft Dog Treats",
        "chip-chops", "dogs", "dog-treats",
        "Tender, bite-sized diced real chicken cubes gently oven-baked with zero added sugar for irresistible daily training rewards.",
        "/images/prod-dog-treats.jpg", ["High Protein", "Training Treats", "Bestseller"], True,
        {"Flavor": "Real Chicken", "Texture": "Soft Diced Cubes"},
        [("CHP-DC-70G", "70g Pouch", 70, 185), ("CHP-DC-210G", "Pack of 3 (210g)", 210, 510)],
    ),
    (
        "chip-chops-roast-duck-sweet-potato",
        "Chip Chops Roast Duck & Sweet Potato Wraps Dog Treats",
        "chip-chops", "dogs", "dog-treats",
        "Savory lean duck meat wrapped around fiber-rich sweet potato slices — gentle on sensitive stomachs and high in natural beta-carotene.",
        "/images/prod-dog-treats.jpg", ["Sensitive Stomach", "High Protein"], False,
        {"Flavor": "Duck & Sweet Potato", "Digestibility": "High"},
        [("CHP-DK-70G", "70g Pouch", 70, 210)],
    ),
    (
        "meat-up-calcium-bone-jar",
        "Meat Up Calcium Bone Dog Treats Value Jar",
        "meat-up", "dogs", "dog-treats",
        "Enriched with bioavailable calcium and phosphorus to strengthen growing puppy teeth, adult jaws, and reduce tartar build-up.",
        "/images/prod-dog-treats.jpg", ["Calcium Rich", "Dental Care", "Value Pack", "Bestseller"], True,
        {"Shape": "Mini Calcium Bones", "Key Benefit": "Strong Bones & Teeth"},
        [("MTU-CB-240G", "240g Jar (30 Bones)", 240, 229), ("MTU-CB-500G", "500g Mega Jar (60 Bones)", 500, 420)],
    ),
    (
        "meat-up-real-chicken-biscuits",
        "Meat Up Real Chicken Flavored Crunchy Dog Biscuits",
        "meat-up", "dogs", "dog-treats",
        "Oven-baked bone-shaped dog biscuits fortified with Omega 3 & 6 fatty acids and vitamins for shiny coat and happy snacking.",
        "/images/prod-dog-treats.jpg", ["Value Pack", "Adult", "Puppy"], False,
        {"Flavor": "Chicken", "Format": "Baked Biscuits Jar"},
        [("MTU-BSC-500G", "500g Jar", 500, 199), ("MTU-BSC-1KG", "1 kg Value Jar", 1000, 349)],
    ),
    (
        "meat-up-munchy-sticks-mutton",
        "Meat Up Rawhide Munchy Sticks — Mutton Flavor",
        "meat-up", "dogs", "dog-treats",
        "Chewy rawhide munchy sticks flavored with savory mutton to satisfy natural chewing instincts and protect household furniture.",
        "/images/prod-dog-treats.jpg", ["Chew Sticks", "Value Pack"], False,
        {"Flavor": "Mutton", "Format": "Rawhide Munchy Sticks"},
        [("MTU-MNC-400G", "400g Pack", 400, 195), ("MTU-MNC-1KG", "1 kg Mega Pack", 1000, 449)],
    ),
    (
        "goodies-energy-lamb-bone-treats",
        "Goodies Energy Treat Lamb Flavored Chew Bones",
        "goodies", "dogs", "dog-treats",
        "Vegetable-protein based digestible chew bones with savory lamb flavor, bromelain enzymes, and zero rawhide for safe daily chewing.",
        "/images/prod-dog-treats.jpg", ["Rawhide Free", "Dental Care"], False,
        {"Flavor": "Lamb", "Rawhide Free": "Yes"},
        [("GDS-LMB-500G", "500g Pack", 500, 440)],
    ),
    (
        "goodies-dental-chlorophyll-twists",
        "Goodies Dental Bone Chlorophyll Breath-Freshening Twists",
        "goodies", "dogs", "dog-treats",
        "Twisted dental chews with natural chlorophyll and peppermint extract to scrub plaque and neutralize bad doggy breath.",
        "/images/prod-dog-treats.jpg", ["Dental Care", "Fresh Breath"], False,
        {"Flavor": "Chlorophyll Mint", "Benefit": "Fresh Breath & Tartar Control"},
        [("GDS-CHL-500G", "500g Value Pack", 500, 460)],
    ),
    (
        "jerhigh-spinach-chicken-sticks",
        "JerHigh Spinach & Real Chicken Soft Dog Sticks",
        "jerhigh", "dogs", "dog-treats",
        "Real chicken meat blended with iron-rich spinach into soft, breakable sticks suitable for both puppies and adult dogs.",
        "/images/prod-dog-treats.jpg", ["Puppy", "Adult", "Training Treats"], False,
        {"Flavor": "Chicken & Spinach", "Origin": "Thailand"},
        [("JRH-SPN-70G", "70g Pouch", 70, 185), ("JRH-SPN-210G", "Pack of 3 (210g)", 210, 520)],
    ),
    (
        "jerhigh-strawberry-puppy-sticks",
        "JerHigh Strawberry & Chicken Soft Puppy Treats",
        "jerhigh", "dogs", "dog-treats",
        "Gentle, antioxidant-rich strawberry and chicken meat sticks specially crafted to reward growing puppies during potty and leash training.",
        "/images/prod-dog-treats.jpg", ["Puppy", "Training Treats"], False,
        {"Flavor": "Strawberry & Chicken", "Life Stage": "Puppy & Small Breeds"},
        [("JRH-STR-70G", "70g Pouch", 70, 185)],
    ),
    (
        "pedigree-biscrok-gravy-bones",
        "Pedigree Biscrok Gravy Bones Crunchy Dog Biscuits",
        "pedigree", "dogs", "dog-treats",
        "Classic oven-baked bone-shaped biscuits coated in savory chicken gravy with calcium, vitamins, and zero artificial colors.",
        "/images/prod-dog-treats.jpg", ["Adult", "Value Pack", "Bestseller"], False,
        {"Flavor": "Chicken Gravy", "Type": "Crunchy Biscuits"},
        [("PED-BSC-500G", "500g Pack", 500, 175), ("PED-BSC-900G", "900g Family Pack", 900, 295)],
    ),
    (
        "pedigree-meat-jerky-roasted-lamb",
        "Pedigree Meat Jerky Stix — Roasted Lamb",
        "pedigree", "dogs", "dog-treats",
        "Soft, chewy meat jerky sticks with low fat and rich roasted lamb taste — great for rewarding active adult dogs after walks.",
        "/images/prod-dog-treats.jpg", ["Adult", "Bestseller"], False,
        {"Flavor": "Roasted Lamb", "Texture": "Chewy Jerky Stix"},
        [("PED-JRK-60G", "60g Pouch", 60, 140), ("PED-JRK-180G", "Pack of 3 (180g)", 180, 399)],
    ),
    (
        "pedigree-rodeo-duos-chicken-bacon",
        "Pedigree Rodeo Duos Chicken & Bacon Twisted Chews",
        "pedigree", "dogs", "dog-treats",
        "Spiral twisted dual-flavor chews enriched with Omega 3, Vitamin E, and minerals for playful afternoon treating.",
        "/images/prod-dog-treats.jpg", ["Adult", "Chew Sticks"], False,
        {"Flavor": "Chicken & Bacon", "Pack": "7 Twists (123g)"},
        [("PED-RDO-123G", "123g Pack (7 Sticks)", 123, 190)],
    ),
    (
        "pedigree-ranchos-superfoods-chicken",
        "Pedigree Ranchos Superfoods Chicken & Cranberry Treats",
        "pedigree", "dogs", "dog-treats",
        "100% real chicken breast slices paired with antioxidant cranberries, gently air-dried with no artificial flavors.",
        "/images/prod-dog-treats.jpg", ["High Protein", "Adult"], False,
        {"Ingredients": "Real Chicken & Cranberry", "Format": "Air-Dried Slices"},
        [("PED-RNC-70G", "70g Pouch", 70, 230)],
    ),
    (
        "drools-skin-coat-chewable-treats",
        "Drools Absolute Skin & Coat Functional Dog Treats",
        "drools", "dogs", "dog-treats",
        "Delicious daily soft chews fortified with salmon oil, biotin, and zinc to reduce shedding and nourish dry skin.",
        "/images/prod-dog-treats.jpg", ["Skin & Coat", "Vet Recommended"], False,
        {"Key Actives": "Omega 3 & 6, Biotin", "Benefit": "Lustrous Coat"},
        [("DRL-SC-150G", "150g Jar", 150, 245)],
    ),
    (
        "drools-chicken-egg-biscuits-jar",
        "Drools Chicken & Egg Oven-Baked Dog Biscuits",
        "drools", "dogs", "dog-treats",
        "Crunchy protein-rich biscuits made with real chicken and whole egg powder for healthy snacking and tartar scrubbing.",
        "/images/prod-dog-treats.jpg", ["Value Pack", "Adult"], False,
        {"Flavor": "Chicken & Egg", "Format": "Resealable Jar"},
        [("DRL-CEB-900G", "900g Jar", 900, 285)],
    ),
    (
        "gnawlers-puppy-snack-dental-stick",
        "Gnawlers Puppy Snack Soft Calcium Dental Chew Sticks",
        "gnawlers", "dogs", "dog-treats",
        "Specially softened teething dental sticks for puppies 3+ months to soothe sore gums and build healthy chewing habits.",
        "/images/prod-dog-treats.jpg", ["Puppy", "Dental Care", "Calcium Rich"], False,
        {"Life Stage": "Puppy (3-12 Months)", "Texture": "Gentle Teething Chew"},
        [("GNW-PUP-270G", "270g Pack", 270, 340)],
    ),
    (
        "bark-out-loud-salmon-calming-chews",
        "Bark Out Loud Calming & Immunity Soft Chews for Dogs",
        "bark-out-loud", "dogs", "dog-treats",
        "Vet-formulated functional chews with ashwagandha, L-theanine, and chamomile to help dogs stay calm during fireworks, travel, and grooming.",
        "/images/prod-dog-treats.jpg", ["Vet Recommended", "Calming", "Organic"], False,
        {"Key Actives": "Chamomile, L-Theanine, Ashwagandha", "Count": "30 Soft Chews"},
        [("BOL-CLM-120G", "30 Chews Jar (120g)", 120, 449)],
    ),
    (
        "huft-saras-dehydrated-chicken-jerky",
        "HUFT Sara's Single-Ingredient Dehydrated Chicken Jerky",
        "huft", "dogs", "dog-treats",
        "100% human-grade chicken breast slowly dehydrated at low temperature — zero preservatives, zero grains, pure lean protein.",
        "/images/prod-dog-treats.jpg", ["Grain-Free", "High Protein", "Organic"], True,
        {"Ingredients": "100% Chicken Breast", "Preservatives": "None"},
        [("HUFT-DCJ-70G", "70g Pouch", 70, 299), ("HUFT-DCJ-150G", "150g Pack", 150, 549)],
    ),

    # ===================== DOG TOYS (18) =====================
    (
        "huft-tuggables-braided-cotton-rope",
        "HUFT Tuggables Heavy-Duty Braided Cotton Rope Dog Toy",
        "huft", "dogs", "beds-toys",
        "Sturdy tightly-braided natural cotton rope toy built for energetic tug-of-war games while naturally flossing teeth during play.",
        "/images/prod-toys-bed.jpg", ["Dental Care", "Puppy", "Adult", "Bestseller"], True,
        {"Material": "100% Braided Cotton", "Play Style": "Tug & Dental Floss"},
        [("HUFT-TUG-M", "Medium (30 cm)", 220, 349), ("HUFT-TUG-L", "Large (45 cm)", 380, 499)],
    ),
    (
        "huft-jean-deer-plush-rope-toy",
        "HUFT Jean Deer Denim Plush & Rope Squeaky Dog Toy",
        "huft", "dogs", "beds-toys",
        "Soft cotton denim plush buddy with an internal squeaker and knotted rope limbs — great for snuggling, gentle fetching, and tugging.",
        "/images/prod-toys-bed.jpg", ["Plush Toy", "Squeaky", "Puppy"], False,
        {"Material": "Cotton Denim & Rope", "Feature": "Built-In Squeaker", "Length": "43 cm"},
        [("HUFT-JDR-STD", "Standard (43 cm)", 240, 499)],
    ),
    (
        "huft-chewtastic-donut-rubber-toy",
        "HUFT Chewtastic Textured Natural Rubber Donut Chew Toy",
        "huft", "dogs", "beds-toys",
        "Textured ring-shaped chew toy with nubs that massage gums and clean teeth while satisfying aggressive chewers.",
        "/images/prod-toys-bed.jpg", ["Heavy Chewer", "Dental Care"], False,
        {"Material": "Natural Non-Toxic Rubber", "Shape": "Textured Donut"},
        [("HUFT-DNT-M", "Medium (12 cm)", 210, 399)],
    ),
    (
        "chuckit-ultra-rubber-fetch-ball",
        "Chuckit! Ultra High-Bounce Natural Rubber Fetch Ball (Pack of 2)",
        "chuckit", "dogs", "beds-toys",
        "Extra-thick natural rubber core engineered for ultra-high bounce, water floatation, and high-visibility park fetch sessions.",
        "/images/prod-toys-bed.jpg", ["Heavy Chewer", "Fetch Toy", "Bestseller"], True,
        {"Material": "Heavy-Duty Natural Rubber", "Floats in Water": "Yes", "Pack": "2 Balls"},
        [("CHK-UB-M2", "Medium 2.5\" (Pack of 2)", 180, 799), ("CHK-UB-L2", "Large 3\" (Pack of 2)", 260, 999)],
    ),
    (
        "chuckit-classic-ball-launcher",
        "Chuckit! Classic 26M Hands-Free Dog Ball Launcher",
        "chuckit", "dogs", "beds-toys",
        "Ergonomic 26-inch thrower that triples your throwing distance and lets you pick up slobbery balls completely hands-free.",
        "/images/prod-toys-bed.jpg", ["Fetch Toy", "Outdoor"], False,
        {"Length": "26 Inches", "Includes": "1 Medium Tennis Ball"},
        [("CHK-LNC-26", "26M Launcher + Ball", 310, 1199)],
    ),
    (
        "gigwi-plush-friendz-squeaky-fox",
        "GiGwi Plush Friendz Crinkle & Squeaky Fox Dog Toy",
        "gigwi", "dogs", "beds-toys",
        "Soft stuffing-light plush fox with dual squeakers and crinkle paper tail designed to trigger playful hunting instincts safely.",
        "/images/prod-toys-bed.jpg", ["Plush Toy", "Squeaky", "Small Breed"], False,
        {"Material": "Soft Plush & Crinkle Foil", "Sound": "Internal Squeaker"},
        [("GGW-FOX-M", "Medium Plush Fox", 150, 549)],
    ),
    (
        "gigwi-suppa-puppa-teething-bone",
        "GiGwi Suppa Puppa Soft TPR Puppy Teething Bone",
        "gigwi", "dogs", "beds-toys",
        "Gentle thermo-plastic rubber bone sized for tiny puppy mouths with soothing ridges to ease teething discomfort.",
        "/images/prod-toys-bed.jpg", ["Puppy", "Dental Care"], False,
        {"Life Stage": "Puppy (2-9 Months)", "Material": "Soft Safe TPR"},
        [("GGW-PUP-S", "Small Puppy Bone", 90, 329)],
    ),
    (
        "fofos-spiky-tpr-dental-chew-ball",
        "Fofos Tough TPR Spiky Dental Squeaky Chew Ball",
        "fofos", "dogs", "beds-toys",
        "Bounce-ready spiky rubber ball with hidden squeaker that massages gums, reduces tartar, and keeps active dogs engaged.",
        "/images/prod-toys-bed.jpg", ["Dental Care", "Squeaky", "Heavy Chewer"], False,
        {"Material": "Food-Grade TPR", "Feature": "Squeaky & Spiky"},
        [("FFS-SPK-M", "Medium (8 cm)", 140, 399), ("FFS-SPK-L", "Large (10 cm)", 210, 499)],
    ),
    (
        "fofos-interactive-treat-wobbler",
        "Fofos Interactive Treat-Dispensing Tumbler Toy for Dogs",
        "fofos", "dogs", "beds-toys",
        "Weighted wobble feeder that rocks unpredictably and dispenses kibble or treats as your dog paws and nudges it — slows eating and beats boredom.",
        "/images/prod-toys-bed.jpg", ["Enrichment", "Slow Feeder", "Bestseller"], True,
        {"Type": "Interactive Puzzle Dispenser", "Material": "BPA-Free ABS"},
        [("FFS-WBL-STD", "Standard Tumbler", 380, 699)],
    ),
    (
        "trixie-activity-snack-ball",
        "Trixie Natural Rubber Activity Treat-Dispensing Snack Ball",
        "trixie", "dogs", "beds-toys",
        "Quiet-rolling rubber labyrinth ball that rewards curiosity with dry kibble or small treats as your dog rolls it across the floor.",
        "/images/prod-toys-bed.jpg", ["Enrichment", "Adult", "Puppy"], False,
        {"Diameter": "11 cm", "Material": "Quiet Natural Rubber"},
        [("TRX-SNK-11", "11 cm Snack Ball", 220, 525)],
    ),
    (
        "trixie-dentafun-mint-rugby-ball",
        "Trixie DentaFun Mint-Scented Natural Rubber Rugby Ball",
        "trixie", "dogs", "beds-toys",
        "Grooved mint-infused rubber rugby ball that cleans between teeth and freshens breath during fetch and chew sessions.",
        "/images/prod-toys-bed.jpg", ["Dental Care", "Fresh Breath"], False,
        {"Flavor": "Fresh Mint", "Length": "11 cm"},
        [("TRX-RBY-11", "11 cm Rugby Ball", 190, 425)],
    ),
    (
        "trixie-double-knot-cotton-tug",
        "Trixie Natural Cotton Double-Knot Tug & Chew Rope",
        "trixie", "dogs", "beds-toys",
        "Classic unbleached cotton rope tug toy with chunky knots on both ends for interactive strength play and gum massage.",
        "/images/prod-toys-bed.jpg", ["Dental Care", "Value Pack"], False,
        {"Material": "Natural Cotton Blend", "Length": "33 cm"},
        [("TRX-ROP-33", "33 cm Rope Tug", 195, 225), ("TRX-ROP-50", "50 cm XL Rope Tug", 390, 395)],
    ),
    (
        "kong-puppy-teething-rubber-toy",
        "KONG Puppy Soft Natural Rubber Teething & Treat Toy",
        "kong", "dogs", "beds-toys",
        "Specially formulated soft KONG puppy rubber that eases teething gums and stuffs easily with puppy paste or kibble for crate training.",
        "/images/prod-toys-bed.jpg", ["Puppy", "Enrichment", "Bestseller"], True,
        {"Life Stage": "Puppy (Up to 9 Months)", "Material": "Soft Puppy Rubber"},
        [("KNG-PUP-S", "Small (Up to 9 kg)", 110, 745), ("KNG-PUP-M", "Medium (7-16 kg)", 160, 945)],
    ),
    (
        "kong-wobbler-food-dispenser",
        "KONG Wobbler Action-Packed Food Dispensing Dog Toy",
        "kong", "dogs", "beds-toys",
        "Heavy-duty dishwasher-safe food dispenser that sits upright until pushed, turning mealtime into stimulating mental exercise.",
        "/images/prod-toys-bed.jpg", ["Enrichment", "Heavy Chewer"], False,
        {"Material": "FDA Food-Grade Polymer", "Dishwasher Safe": "Yes"},
        [("KNG-WBL-S", "Small Wobbler", 420, 1695), ("KNG-WBL-L", "Large Wobbler", 620, 2195)],
    ),
    (
        "kong-wild-knots-plush-bear",
        "KONG Wild Knots Plush Bear with Internal Knotted Rope",
        "kong", "dogs", "beds-toys",
        "Soft teddy bear exterior hiding a durable knotted rope skeleton and minimal stuffing for less mess and long-lasting cuddles.",
        "/images/prod-toys-bed.jpg", ["Plush Toy", "Squeaky", "Bestseller"], False,
        {"Core": "Internal Knotted Rope", "Stuffing": "Minimal"},
        [("KNG-WKB-SM", "Small/Medium Bear", 180, 995), ("KNG-WKB-ML", "Medium/Large Bear", 290, 1345)],
    ),
    (
        "foodie-puppies-squeaky-rubber-chicken",
        "Foodie Puppies Classic Screaming Squeaky Latex Chicken Toy",
        "foodie-puppies", "dogs", "beds-toys",
        "Hilarious loud-squeaking soft latex chicken toy that instantly grabs your dog's attention for lively indoor fetch.",
        "/images/prod-toys-bed.jpg", ["Squeaky", "Value Pack"], False,
        {"Material": "Non-Toxic Latex", "Length": "30 cm"},
        [("FP-CHK-30", "30 cm Squeaky Chicken", 130, 249)],
    ),
    (
        "foodie-puppies-snuffle-mat-foraging",
        "Foodie Puppies Interactive Foraging Snuffle Mat for Dogs",
        "foodie-puppies", "dogs", "beds-toys",
        "Machine-washable polar fleece foraging mat — hide dry kibble or treats inside the folds so 10 minutes of sniffing equals 30 minutes of walking.",
        "/images/prod-toys-bed.jpg", ["Enrichment", "Slow Feeder", "Washable"], True,
        {"Material": "Soft Fleece & Anti-Slip Base", "Size": "50 x 50 cm"},
        [("FP-SNF-50", "50 x 50 cm Snuffle Mat", 450, 799)],
    ),
    (
        "pets-empire-soft-rubber-frisbee",
        "Pets Empire Flexible Soft Rubber Flying Disc Frisbee",
        "pets-empire", "dogs", "beds-toys",
        "Gentle-on-teeth aerodynamic rubber frisbee that flies straight at the park and doubles as a portable travel water bowl.",
        "/images/prod-toys-bed.jpg", ["Fetch Toy", "Outdoor"], False,
        {"Diameter": "22 cm", "Material": "Flexible Silicone Rubber"},
        [("PTE-FRB-22", "22 cm Soft Frisbee", 160, 299)],
    ),

    # ===================== DOG FOOD, BOWLS, GROOMING & HEALTH (16) =====================
    (
        "henlo-baked-dry-dog-food-chicken",
        "Henlo Baked Complete Dry Dog Food — Chicken, Egg & Vegetables",
        "henlo", "dogs", "dog-food",
        "100% human-grade ingredients gently oven-baked (not extruded) in India with real chicken, eggs, and prebiotics for superior digestibility.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "High Protein", "Baked", "Bestseller"], True,
        {"Method": "Oven-Baked Kibble", "Origin": "India", "Life Stage": "Adult Dogs"},
        [("HNL-BAK-1.4KG", "1.4 kg Pack", 1400, 1299), ("HNL-BAK-2.8KG", "2.8 kg Pack", 2800, 2399)],
    ),
    (
        "huft-saras-wholesome-chicken-rice",
        "HUFT Sara's Wholesome Fresh Chicken & Brown Rice Ready Meal",
        "huft", "dogs", "dog-food",
        "Ready-to-eat preservative-free fresh Indian home-style meal cooked with shredded chicken, brown rice, pumpkin, and turmeric.",
        "/images/prod-dog-wet-food.jpg", ["Adult", "Wet Food", "Organic"], False,
        {"Format": "Ready-to-Eat Fresh Pouches", "Preservatives": "Zero"},
        [("HUFT-SW-6", "Pack of 6 x 300g", 1800, 990), ("HUFT-SW-12", "Pack of 12 x 300g", 3600, 1890)],
    ),
    (
        "royal-canin-labrador-retriever-adult",
        "Royal Canin Labrador Retriever Adult Dry Dog Food",
        "royal-canin", "dogs", "dog-food",
        "Donut-shaped kibble designed to slow fast-eating Labradors, with controlled calories, EPA/DHA for joints, and borage oil for water-resistant coat.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Breed Specific", "Bestseller"], True,
        {"Breed": "Labrador Retriever (15m+)", "Benefit": "Weight & Joint Support"},
        [("RC-LAB-3KG", "3 kg Pack", 3000, 3050), ("RC-LAB-12KG", "12 kg Pack", 12000, 10200)],
    ),
    (
        "royal-canin-german-shepherd-adult",
        "Royal Canin German Shepherd Adult Dry Dog Food",
        "royal-canin", "dogs", "dog-food",
        "Ultra-digestible LIP proteins and targeted fibers tailored for German Shepherd digestive sensitivity, hip/joint health, and lush coat.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Breed Specific"], False,
        {"Breed": "German Shepherd (15m+)", "Benefit": "Digestive & Joint Care"},
        [("RC-GSD-3KG", "3 kg Pack", 3000, 3100), ("RC-GSD-11KG", "11 kg Pack", 11000, 9950)],
    ),
    (
        "farmina-nd-ancestral-grain-chicken",
        "Farmina N&D Low Ancestral Grain Chicken & Pomegranate Adult",
        "farmina-nd", "dogs", "dog-food",
        "Italian nutrition with 60% animal protein, organic spelt and oats, and antioxidant pomegranate for low-glycemic sustained energy.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "High Protein", "Imported"], False,
        {"Flavor": "Chicken & Pomegranate", "Origin": "Italy"},
        [("FRM-AG-2.5KG", "2.5 kg Pack", 2500, 2750), ("FRM-AG-12KG", "12 kg Pack", 12000, 9850)],
    ),
    (
        "drools-optimum-performance-adult",
        "Drools Optimum Performance Adult Dry Dog Food",
        "drools", "dogs", "dog-food",
        "Energy-dense chicken formula fortified with glucosamine and antioxidants for active working breeds, Indie dogs, and multi-dog households.",
        "/images/prod-dog-dry-food.jpg", ["Adult", "Value Pack"], False,
        {"Flavor": "Real Chicken", "Suitable For": "All Adult Breeds"},
        [("DRL-OPT-10KG", "10 kg Pack", 10000, 1799), ("DRL-OPT-20KG", "20 kg Kennel Pack", 20000, 3299)],
    ),
    (
        "himalaya-furglow-skin-coat-tonic",
        "Himalaya Furglow Omega 3 & 6 Skin & Coat Liquid Tonic",
        "himalaya", "dogs", "health-supplements",
        "Plant-derived Omega 6 & 3 fatty acids with zinc and selenium to stop dandruff, relieve dry itchy skin, and bring out mirror-like coat shine.",
        "/images/prod-supplements.jpg", ["Skin & Coat", "Vet Recommended", "Bestseller"], True,
        {"Suitable For": "Dogs & Cats", "Key Benefit": "Anti-Shedding & Glossy Coat"},
        [("HIM-FRG-200ML", "200 ml Bottle", 200, 320), ("HIM-FRG-400ML", "400 ml Bottle", 400, 560)],
    ),
    (
        "himalaya-erina-ep-tick-powder",
        "Himalaya Erina EP Herbal Tick & Flea Dusting Powder",
        "himalaya", "dogs", "grooming-bath",
        "Neem and eucalyptus herbal dusting powder for between-bath tick/flea protection and cooling odor control in Madurai's summer heat.",
        "/images/prod-grooming-shampoo.jpg", ["Tick & Flea", "Organic", "Bestseller"], False,
        {"Key Herbs": "Neem & Eucalyptus", "Format": "Dry Dusting Powder"},
        [("HIM-ERP-150G", "150g Shaker Bottle", 150, 235)],
    ),
    (
        "wahl-oatmeal-itch-relief-shampoo",
        "Wahl Oatmeal & Coconut Lime Verbena Soothing Dog Shampoo",
        "wahl", "dogs", "grooming-bath",
        "Concentrated PEG-80 free USA-formulated oatmeal shampoo that calms dry, irritated skin while leaving a crisp coconut-lime scent.",
        "/images/prod-grooming-shampoo.jpg", ["Sensitive Skin", "Grooming"], False,
        {"Key Ingredients": "Oatmeal, Aloe, Coconut", "Concentrated": "Yes (70% more lather)"},
        [("WHL-OAT-700ML", "700 ml Bottle", 700, 749)],
    ),
    (
        "beaphar-anti-tick-flea-collar",
        "Beaphar Herbal Anti-Tick & Flea Repellent Dog Collar",
        "beaphar", "dogs", "grooming-bath",
        "Water-resistant adjustable 65 cm collar infused with natural margosa (neem) and lavandin oils for up to 4 months of continuous outdoor protection.",
        "/images/prod-harness-leash.jpg", ["Tick & Flea", "Organic"], False,
        {"Duration": "Up to 4 Months", "Length": "65 cm Adjustable"},
        [("BPH-CLR-65", "65 cm Adjustable Collar", 80, 495)],
    ),
    (
        "pets-empire-stainless-steel-bowls",
        "Pets Empire Anti-Skid Stainless Steel Dog Bowl (Set of 2)",
        "pets-empire", "dogs", "walk-gear",
        "Rust-proof food-grade stainless steel food & water bowls with removable non-slip rubber base to prevent noisy floor sliding.",
        "/images/prod-toys-bed.jpg", ["Value Pack", "Washable"], False,
        {"Material": "Food-Grade Stainless Steel", "Pack": "Set of 2 Bowls"},
        [("PTE-BWL-M", "Medium 700 ml (Set of 2)", 360, 399), ("PTE-BWL-L", "Large 1100 ml (Set of 2)", 480, 529)],
    ),
    (
        "foodie-puppies-slow-feeder-maze-bowl",
        "Foodie Puppies Anti-Gulping Slow Feeder Maze Dog Bowl",
        "foodie-puppies", "dogs", "walk-gear",
        "Interactive raised-maze bowl that slows mealtime by up to 10x, preventing bloating, choking, and indigestion in eager eaters.",
        "/images/prod-toys-bed.jpg", ["Slow Feeder", "Enrichment"], False,
        {"Material": "BPA-Free Food-Safe PP", "Diameter": "20 cm"},
        [("FP-SLW-20", "Medium Maze Bowl (Teal)", 260, 399)],
    ),
    (
        "trixie-slicker-deshedding-brush",
        "Trixie Soft Wire Slicker De-Shedding Grooming Brush",
        "trixie", "dogs", "grooming-bath",
        "Gentle angled stainless pins with coated tips that lift dead undercoat and detangle mats on Golden Retrievers, Shih Tzus, and Persians.",
        "/images/prod-grooming-shampoo.jpg", ["Grooming", "Bestseller"], False,
        {"Handle": "Non-Slip Soft Grip", "Suitable For": "Dogs & Long-Hair Cats"},
        [("TRX-SLK-M", "Medium Brush + Comb", 160, 475)],
    ),
    (
        "trixie-nail-clipper-safety-guard",
        "Trixie Stainless Steel Pet Nail Clipper with Safety Stop",
        "trixie", "dogs", "grooming-bath",
        "Sharp stainless blades with built-in safety stop plate and spring lock to prevent over-cutting your pet's quick at home.",
        "/images/prod-grooming-shampoo.jpg", ["Grooming"], False,
        {"Material": "Stainless Steel & Rubber Grip", "Safety Lock": "Yes"},
        [("TRX-NCL-16", "16 cm Deluxe Clipper", 140, 525)],
    ),
    (
        "huft-elevated-double-diner-stand",
        "HUFT Elevated Double Diner Dog Feeding Stand with Steel Bowls",
        "huft", "dogs", "walk-gear",
        "Ergonomic raised wooden-and-steel feeding station that reduces neck strain and supports healthier digestion for medium and large dogs.",
        "/images/prod-toys-bed.jpg", ["Accessories", "Adult"], False,
        {"Includes": "2 Removable Steel Bowls", "Benefit": "Ergonomic Posture"},
        [("HUFT-DNR-M", "Medium Stand (2 x 750ml)", 1400, 1499), ("HUFT-DNR-L", "Large Stand (2 x 1200ml)", 1900, 1899)],
    ),
    (
        "huft-waterproof-dog-raincoat",
        "HUFT Monsoon Waterproof Reflective Dog Raincoat",
        "huft", "dogs", "walk-gear",
        "Lightweight breathable waterproof coat with hood, reflective safety piping, and leash slit for dry monsoon walks in Madurai.",
        "/images/prod-harness-leash.jpg", ["Outdoor", "Walk Gear"], False,
        {"Material": "Waterproof Polyester", "Feature": "Reflective Trim & Leash Slot"},
        [("HUFT-RNC-M", "Medium (Back 45 cm)", 220, 999), ("HUFT-RNC-L", "Large (Back 55 cm)", 280, 1199)],
    ),

    # ===================== CAT TREATS & TOYS (14) =====================
    (
        "temptations-tasty-chicken-cat-treats",
        "Temptations Tasty Chicken Crunchy & Soft-Center Cat Treats",
        "temptations", "cats", "cat-treats",
        "Shake the pouch and watch your cat come running! Dual-texture pockets with crunchy outside, soft savory chicken center, and under 2 kcal per treat.",
        "/images/prod-cat-wet-food.jpg", ["Adult", "Bestseller", "Crunchy"], True,
        {"Flavor": "Tasty Chicken", "Calories": "Under 2 kcal / treat"},
        [("TMP-CHK-85G", "85g Pouch", 85, 195), ("TMP-CHK-180G", "180g Mega Tub", 180, 395)],
    ),
    (
        "temptations-tempting-tuna-cat-treats",
        "Temptations Tempting Tuna Flavor Cat Treats",
        "temptations", "cats", "cat-treats",
        "Irresistible tuna-flavored pocket treats enriched with vitamins and minerals for daily bonding and indoor enrichment.",
        "/images/prod-cat-wet-food.jpg", ["Adult", "Bestseller"], False,
        {"Flavor": "Tempting Tuna", "Texture": "Crunchy Outside, Soft Inside"},
        [("TMP-TUN-85G", "85g Pouch", 85, 195)],
    ),
    (
        "temptations-seafood-medley-treats",
        "Temptations Seafood Medley Cat Treats",
        "temptations", "cats", "cat-treats",
        "Delicious ocean blend of shrimp, salmon, and tuna flavors sealed in a stay-fresh resealable pouch.",
        "/images/prod-cat-wet-food.jpg", ["Adult"], False,
        {"Flavor": "Seafood Medley", "Life Stage": "Adult Cats"},
        [("TMP-SEA-85G", "85g Pouch", 85, 195)],
    ),
    (
        "meowsi-dehydrated-anchovies-crunchies",
        "Meowsi by HUFT Dehydrated Anchovies Single-Ingredient Cat Treats",
        "meowsi", "cats", "cat-treats",
        "100% real whole sun-dried anchovies packed with natural Omega-3 for glossy coat, heart health, and zero fillers.",
        "/images/prod-cat-wet-food.jpg", ["Grain-Free", "High Protein", "Organic"], True,
        {"Ingredients": "100% Whole Anchovies", "Preservatives": "None"},
        [("MWS-ANC-35G", "35g Pouch", 35, 199)],
    ),
    (
        "meowsi-crunchies-4in1-party-pack",
        "Meowsi Crunchies 4-in-1 Assorted Grain-Free Cat Treats",
        "meowsi", "cats", "cat-treats",
        "Party assortment of dehydrated chicken hearts, chicken liver, salmon, and anchovies — pure human-grade meat & fish protein.",
        "/images/prod-cat-wet-food.jpg", ["Grain-Free", "High Protein", "Bestseller"], False,
        {"Flavors": "Chicken Heart, Liver, Salmon, Anchovies", "Grain Free": "Yes"},
        [("MWS-4IN1-35G", "35g Party Pouch", 35, 199)],
    ),
    (
        "meo-creamy-cat-treats-bonito",
        "Me-O Creamy Lickable Cat Treats — Bonito Flavor",
        "me-o", "cats", "cat-treats",
        "Velvety Japanese bonito fish puree enriched with taurine, Omega-6, and zinc; serve straight from the sachet or over dry kibble.",
        "/images/prod-cat-wet-food.jpg", ["Adult", "Kitten", "Bestseller"], False,
        {"Flavor": "Bonito Fish", "Format": "4 x 15g Sachets"},
        [("MEO-BON-4", "Pack of 4 Sachets (60g)", 60, 145), ("MEO-BON-12", "Bundle of 12 Sachets", 180, 410)],
    ),
    (
        "meo-creamy-cat-treats-crab",
        "Me-O Creamy Lickable Cat Treats — Crab Flavor",
        "me-o", "cats", "cat-treats",
        "Savory crab puree sachets that help hydrate fussy cats while delivering essential vision-supporting taurine.",
        "/images/prod-cat-wet-food.jpg", ["Adult", "Kitten"], False,
        {"Flavor": "Crab", "Format": "4 x 15g Sachets"},
        [("MEO-CRB-4", "Pack of 4 Sachets (60g)", 60, 145)],
    ),
    (
        "sheba-melty-maguro-seafood-treats",
        "Sheba Melty Maguro & Seafood Creamy Puree Cat Treats",
        "sheba", "cats", "cat-treats",
        "Gourmet Japanese-recipe tuna and seafood lickable sticks crafted for hand-feeding and pampering finicky indoor cats.",
        "/images/prod-cat-wet-food.jpg", ["Adult", "Imported", "Bestseller"], True,
        {"Flavor": "Maguro & Seafood", "Pack": "4 x 12g Sticks"},
        [("SHB-MLT-4", "48g Pack (4 Sticks)", 48, 190), ("SHB-MLT-12", "Value Pack (12 Sticks)", 144, 520)],
    ),
    (
        "trixie-feather-teaser-wand-cat-toy",
        "Trixie Playing Rod Feather & Leather Teaser Wand for Cats",
        "trixie", "cats", "cat-toys",
        "Interactive 50 cm teaser fishing rod with fluttering natural feathers and leather tassels that awaken your cat's stalk-and-pounce instincts.",
        "/images/prod-toys-bed.jpg", ["Adult", "Kitten", "Enrichment", "Bestseller"], True,
        {"Length": "50 cm", "Style": "Interactive Teaser Wand"},
        [("TRX-FTH-50", "50 cm Feather Teaser Wand", 75, 295)],
    ),
    (
        "trixie-catnip-plush-mice-pack4",
        "Trixie Catnip-Infused Plush Rattle Mice Toy Set (Pack of 4)",
        "trixie", "cats", "cat-toys",
        "Four soft miniature plush mice filled with organic catnip and gentle rattle beads for solo batting and chasing.",
        "/images/prod-toys-bed.jpg", ["Catnip", "Kitten", "Adult"], False,
        {"Pack": "4 Plush Mice", "Includes": "Natural Catnip & Rattle"},
        [("TRX-MIC-4", "Pack of 4 Mice (5 cm)", 60, 275)],
    ),
    (
        "gigwi-melody-chaser-chirping-bird",
        "GiGwi Melody Chaser Motion-Activated Chirping Bird Cat Toy",
        "gigwi", "cats", "cat-toys",
        "Realistic touch-activated sound chip emits lifelike bird chirps whenever your cat bats it, keeping indoor cats active for hours.",
        "/images/prod-toys-bed.jpg", ["Enrichment", "Interactive", "Bestseller"], True,
        {"Feature": "Motion-Activated Bird Sound", "Material": "Plush & Feather"},
        [("GGW-BRD-1", "Chirping Plush Bird", 90, 599)],
    ),
    (
        "fofos-3tier-track-ball-cat-tower",
        "Fofos Interactive 3-Tier Spinning Track Ball Tower for Cats",
        "fofos", "cats", "cat-toys",
        "Sturdy 3-level circular roller track with 3 bright spinning balls and anti-slip pads for solo or multi-cat swatting fun.",
        "/images/prod-toys-bed.jpg", ["Enrichment", "Interactive", "Kitten"], False,
        {"Levels": "3 Tiers + 3 Balls", "Base": "Non-Slip Pads"},
        [("FFS-TWR-3", "3-Tier Ball Tower", 390, 649)],
    ),
    (
        "huft-scratchville-corrugated-scratcher",
        "HUFT ScratchVille S-Curve Corrugated Cardboard Cat Scratcher",
        "huft", "cats", "cat-toys",
        "Eco-friendly reversible curved cardboard scratcher pad & lounger with bonus catnip sachet to save your sofa from sharp claws.",
        "/images/prod-toys-bed.jpg", ["Organic", "Catnip", "Bestseller"], True,
        {"Material": "Recyclable Corrugated Cardboard", "Reversible": "Yes"},
        [("HUFT-SCR-S", "S-Curve Lounger Scratcher", 650, 599)],
    ),
    (
        "trixie-crinkle-plush-cat-tunnel",
        "Trixie Collapsible Crinkle Play Tunnel for Cats & Kittens",
        "trixie", "cats", "cat-toys",
        "Rustling crinkle-foil play tunnel with peephole and dangling pom-pom — folds flat in seconds for easy apartment storage.",
        "/images/prod-toys-bed.jpg", ["Enrichment", "Kitten", "Adult"], False,
        {"Length": "90 cm", "Foldable": "Yes"},
        [("TRX-TNL-90", "90 cm Crinkle Tunnel", 420, 1190)],
    ),

    # ===================== CAT FOOD, LITTER & CARE (8) =====================
    (
        "royal-canin-mother-babycat-dry",
        "Royal Canin Mother & Babycat Ultra-Soft Dry Cat Food",
        "royal-canin", "cats", "cat-food",
        "Easy-to-rehydrate miniature kibbles with prebiotics, DHA, and immune-complex antioxidants for nursing queens and 1–4 month weaning kittens.",
        "/images/prod-cat-dry-food.jpg", ["Kitten", "Vet Recommended", "Bestseller"], True,
        {"Life Stage": "Kitten (1-4 Months) & Mother", "Kibble": "Mini Rehydratable"},
        [("RC-MBC-400G", "400g Pack", 400, 560), ("RC-MBC-2KG", "2 kg Pack", 2000, 2350)],
    ),
    (
        "royal-canin-indoor-27-adult-cat",
        "Royal Canin Indoor 27 Odor-Control Adult Dry Cat Food",
        "royal-canin", "cats", "cat-food",
        "Formulated for apartment indoor cats with moderate calories, hairball-clearing psyllium fibers, and LIP proteins that noticeably reduce litter-box odor.",
        "/images/prod-cat-dry-food.jpg", ["Adult", "Hairball Control", "Odor Control"], False,
        {"Life Stage": "Indoor Adult Cats (1-7y)", "Key Benefit": "Stool Odor Reduction"},
        [("RC-IND-400G", "400g Pack", 400, 540), ("RC-IND-2KG", "2 kg Pack", 2000, 2290)],
    ),
    (
        "sheba-rich-fish-sasami-wet-pouches",
        "Sheba Rich Premium Fish with Sasami Wet Cat Food (Pack of 12)",
        "sheba", "cats", "cat-food",
        "Delicate flakes of real ocean fish and tender chicken breast in succulent gravy for finicky cats.",
        "/images/prod-cat-wet-food.jpg", ["Adult", "Wet Food"], False,
        {"Flavor": "Fish with Sasami", "Pack": "12 x 70g Pouches"},
        [("SHB-FS-12", "12 x 70g Box", 840, 840)],
    ),
    (
        "whiskas-junior-mackerel-wet-kitten",
        "Whiskas Junior (2-12m) Mackerel Wet Kitten Gravy Pouches (Pack of 12)",
        "whiskas", "cats", "cat-food",
        "Soft morsels of real mackerel in savory gravy packed with calcium and taurine for healthy kitten development.",
        "/images/prod-cat-wet-food.jpg", ["Kitten", "Wet Food", "Bestseller"], False,
        {"Life Stage": "Kitten (2-12 Months)", "Flavor": "Mackerel Gravy"},
        [("WHK-JMK-12", "Pack of 12 x 85g", 1020, 600)],
    ),
    (
        "drools-ocean-fish-adult-cat-food",
        "Drools Ocean Fish Complete Adult Dry Cat Food",
        "drools", "cats", "cat-food",
        "Real sardines and mackerel with prebiotics, taurine, and organic minerals for shiny fur and urinary pH balance.",
        "/images/prod-cat-dry-food.jpg", ["Adult", "Value Pack"], False,
        {"Flavor": "Ocean Fish", "Life Stage": "Adult Cats"},
        [("DRL-CAT-1.2KG", "1.2 kg Pack", 1200, 399), ("DRL-CAT-3KG", "3 kg Pack", 3000, 849)],
    ),
    (
        "meat-up-lavender-clumping-litter",
        "Meat Up Lavender Scented Ultra-Clumping Bentonite Cat Litter",
        "meat-up", "cats", "cat-litter",
        "Rapid-absorbing natural bentonite clay that forms tight scoopable clumps in seconds with gentle lavender freshness.",
        "/images/prod-cat-litter.jpg", ["Clumping", "Odor Control", "Value Pack"], False,
        {"Scent": "Lavender", "Dust": "Low Dust"},
        [("MTU-LTR-5KG", "5 kg Pack", 5000, 399), ("MTU-LTR-10KG", "10 kg Value Pack", 10000, 749)],
    ),
    (
        "trixie-dual-sided-cat-grooming-brush",
        "Trixie Gentle Dual-Sided Cat De-Tangling & Shine Brush",
        "trixie", "cats", "cat-litter",
        "Soft nylon bristles on one side and rounded stainless pins on the other to keep short and Persian cat coats silky and mat-free.",
        "/images/prod-grooming-shampoo.jpg", ["Grooming", "Adult", "Kitten"], False,
        {"Type": "Dual Pin & Bristle Brush", "Handle": "Soft Grip"},
        [("TRX-CBR-1", "Standard Cat Brush", 110, 365)],
    ),
    (
        "savic-whisker-friendly-ceramic-cat-bowl",
        "Savic Whisker-Friendly Shallow Ceramic Cat Food Bowl",
        "savic", "cats", "cat-litter",
        "Wide, shallow glazed ceramic dish designed to prevent whisker fatigue while keeping wet and dry cat food fresh and hygienic.",
        "/images/prod-toys-bed.jpg", ["Accessories", "Washable"], False,
        {"Material": "Heavy Glazed Ceramic", "Capacity": "250 ml"},
        [("SVC-CBL-250", "250 ml Shallow Bowl", 320, 449)],
    ),

    # ===================== BIRDS (6) =====================
    (
        "jainsons-big-parrot-12seed-mix",
        "Jainsons Big Parrot 12-Seed Natural Nut & Fruit Mix",
        "jainsons", "birds", "bird-food",
        "Wholesome 12-variety blend of striped sunflower, safflower, peanuts, maize, and dried fruits tailored for Indian Ringnecks, Alexandrines, and Grey Parrots.",
        "/images/prod-bird-fish-food.jpg", ["Organic", "Value Pack"], False,
        {"Birds": "Parrots, Macaws, Conures", "Seeds": "12 Natural Varieties"},
        [("JNS-PRT-1KG", "1 kg Pack", 1000, 299), ("JNS-PRT-2KG", "2 kg Value Pack", 2000, 549)],
    ),
    (
        "jainsons-wooden-parrot-chewing-toy",
        "Jainsons Hanging Natural Wood & Rattan Parrot Chewing Toy",
        "jainsons", "birds", "bird-accessories",
        "Colorful bird-safe vegetable-dyed wooden blocks, woven rattan balls, and metal clasp for hours of beak exercise and cage enrichment.",
        "/images/prod-toys-bed.jpg", ["Enrichment", "Organic"], False,
        {"Material": "Natural Wood & Rattan", "Suitable For": "Parrots, Cockatiels, Lovebirds"},
        [("JNS-BTOY-1", "Hanging Chew Toy (32 cm)", 180, 375)],
    ),
    (
        "jainsons-bird-hanging-feeder-bowl",
        "Jainsons Clip-On Stainless Steel Bird Cage Water & Seed Bowl",
        "jainsons", "birds", "bird-accessories",
        "Rust-free removable steel feeding cup with secure wire cage clamp that stops clever parrots from tipping over food or water.",
        "/images/prod-toys-bed.jpg", ["Accessories", "Washable"], False,
        {"Material": "Stainless Steel", "Mount": "Screw-Clamp Cage Holder"},
        [("JNS-BFD-M", "Medium Cup (300 ml)", 140, 249)],
    ),
    (
        "vitapol-smakers-budgie-honey-sticks",
        "Vitapol Smakers Honey & Sesame Treat Sticks for Budgies (Pack of 2)",
        "vitapol", "birds", "bird-food",
        "Oven-baked European seed treat sticks coated with natural bee honey and mounted on wooden perches for active foraging fun.",
        "/images/prod-bird-fish-food.jpg", ["Imported", "Training Treats"], False,
        {"Origin": "Poland", "Pack": "2 Treat Sticks (90g)"},
        [("VTP-SMK-90G", "Pack of 2 Sticks (90g)", 90, 225)],
    ),
    (
        "boltz-conure-african-grey-nut-mix",
        "Boltz Conure & African Grey Premium Fruit, Nut & Seed Mix",
        "boltz", "birds", "bird-food",
        "Enriched with almonds, pumpkin seeds, dehydrated papaya, and raisins for large parrots needing high-energy enrichment.",
        "/images/prod-bird-fish-food.jpg", ["High Nutrition", "Organic"], False,
        {"Birds": "Sun Conures, African Greys, Cockatoos"},
        [("BLZ-CNG-1KG", "1 kg Zip Pack", 1000, 499)],
    ),
    (
        "trixie-sisal-bird-rope-swing-bell",
        "Trixie Natural Sisal Bird Rope Swing Perch with Bell",
        "trixie", "birds", "bird-accessories",
        "Gentle cotton-and-sisal climbing ring with cheerful chrome bell to stimulate balance and playful chirping in budgie and lovebird cages.",
        "/images/prod-toys-bed.jpg", ["Enrichment", "Accessories"], False,
        {"Diameter": "15 cm", "Material": "Natural Sisal & Wood"},
        [("TRX-BSW-15", "15 cm Rope Ring Swing", 110, 320)],
    ),

    # ===================== FISH & AQUATICS (6) =====================
    (
        "taiyo-grow-fast-floating-pellets",
        "Taiyo Grow Fast Spirulina Floating Fish Food Pellets",
        "taiyo", "fish", "fish-food",
        "Everyday floating mini pellets fortified with spirulina, krill, and stabilized Vitamin C for Goldfish, Koi, and Flowerhorn.",
        "/images/prod-bird-fish-food.jpg", ["Aquatics", "Value Pack", "Bestseller"], False,
        {"Type": "Floating Mini Pellets", "Key Benefit": "Non-Clouding Formula"},
        [("TYO-GF-100G", "100g Pouch", 100, 120), ("TYO-GF-500G", "500g Value Pack", 500, 399)],
    ),
    (
        "optimum-micro-pellets-guppies-tetras",
        "Optimum Micro Pellets for Guppies, Mollies & Neon Tetras",
        "optimum", "fish", "fish-food",
        "Ultra-fine floating micro pellets enriched with astaxanthin and natural probiotics for small-mouthed tropical community fish.",
        "/images/prod-bird-fish-food.jpg", ["Aquatics", "Color Enhancer"], False,
        {"Fish Type": "Guppies, Tetras, Danios, Platies", "Size": "Micro Pellets"},
        [("OPT-MCR-50G", "50g Bottle", 50, 175), ("OPT-MCR-200G", "200g Pouch", 200, 449)],
    ),
    (
        "hikari-goldfish-gold-pellets",
        "Hikari Goldfish Gold Color-Enhancing Floating Baby Pellets",
        "hikari", "fish", "fish-food",
        "Japanese specialty diet designed for Oranda, Ranchu, and Ryukin goldfish to develop vivid red/gold hues and healthy wen growth.",
        "/images/prod-bird-fish-food.jpg", ["Aquatics", "Color Enhancer", "Imported"], False,
        {"Origin": "Japan", "Fish Type": "Fancy Goldfish & Koi"},
        [("HKR-GFG-100G", "100g Pack", 100, 395)],
    ),
    (
        "jainsons-aquarium-silk-plant-driftwood",
        "Jainsons Lifelike Aquarium Silk Plant & Cave Hideout Decor Set",
        "jainsons", "fish", "aquarium-care",
        "Fish-safe non-toxic resin driftwood hideout paired with soft silk foliage that won't tear delicate Betta or Angelfish fins.",
        "/images/prod-toys-bed.jpg", ["Aquatics", "Enrichment"], False,
        {"Material": "Non-Toxic Resin & Soft Silk", "Safe For": "Freshwater & Betta Tanks"},
        [("JNS-AQR-SET", "Hideout + 2 Silk Plants", 340, 449)],
    ),
    (
        "sobo-dual-outlet-aquarium-air-pump",
        "Sobo SB-348A Quiet Dual-Outlet Aquarium Air Pump + Air Stones",
        "sobo", "fish", "aquarium-care",
        "Energy-efficient 5W dual-valve oxygen air pump with adjustable flow control, silicone airline tubing, and 2 bubble stones.",
        "/images/prod-bird-fish-food.jpg", ["Aquatics", "Equipment"], False,
        {"Power": "5W Dual Outlet", "Includes": "2m Tube + 2 Air Stones"},
        [("SBO-348A", "Dual-Outlet Pump Kit", 420, 495)],
    ),
    (
        "tetra-aquasafe-water-conditioner",
        "Tetra AquaSafe Instant Tap Water Conditioner for Aquariums",
        "tetra", "fish", "aquarium-care",
        "Instantly neutralizes harmful chlorine, chloramine, and heavy metals while adding natural slime-coat polymers to reduce fish stress during water changes.",
        "/images/prod-supplements.jpg", ["Aquatics", "Vet Recommended"], False,
        {"Origin": "Germany", "Benefit": "Chlorine & Heavy Metal Neutralizer"},
        [("TTR-AQS-100ML", "100 ml Bottle", 130, 380), ("TTR-AQS-250ML", "250 ml Bottle", 300, 740)],
    ),

    # ===================== SMALL PETS (6) =====================
    (
        "vitapol-smakers-rabbit-carrot-sticks",
        "Vitapol Smakers Carrot & Alfalfa Chew Treat Sticks for Rabbits (Pack of 2)",
        "vitapol", "small-pets", "small-pet-food",
        "Crunchy baked natural carrot, alfalfa, and herb sticks that support natural tooth abrasion and vitamin A intake in rabbits & guinea pigs.",
        "/images/prod-bird-fish-food.jpg", ["Small Pet", "Dental Care", "Imported"], False,
        {"Pets": "Rabbits, Guinea Pigs, Hamsters", "Pack": "2 Sticks (90g)"},
        [("VTP-RBT-90G", "Pack of 2 Sticks (90g)", 90, 235)],
    ),
    (
        "boltz-alfalfa-hay-young-rabbits",
        "Boltz 100% Natural Sun-Dried Alfalfa Hay for Baby Rabbits & Guinea Pigs",
        "boltz", "small-pets", "small-pet-food",
        "Protein- and calcium-rich leafy green alfalfa hay tailored for growing baby rabbits (under 6 months) and nursing mothers.",
        "/images/prod-bird-fish-food.jpg", ["Small Pet", "Organic", "High Protein"], False,
        {"Life Stage": "Young Rabbits (<6m) & Pregnant Does", "Origin": "India"},
        [("BLZ-ALF-500G", "500g Pack", 500, 279), ("BLZ-ALF-1KG", "1 kg Pack", 1000, 499)],
    ),
    (
        "trixie-willow-chew-ball-rabbits",
        "Trixie Natural Untreated Willow Play & Chew Ball for Rabbits",
        "trixie", "small-pets", "small-pet-care",
        "100% edible untreated woven willow twig ball with jingle bell inside — encourages healthy tossing, nibbling, and molar wear.",
        "/images/prod-toys-bed.jpg", ["Small Pet", "Organic", "Enrichment", "Dental Care"], False,
        {"Material": "100% Natural Untreated Willow", "Diameter": "10 cm"},
        [("TRX-WLW-10", "10 cm Willow Chew Ball", 85, 295)],
    ),
    (
        "jainsons-silent-hamster-running-wheel",
        "Jainsons Quiet Solid-Track Hamster Exercise Running Wheel",
        "jainsons", "small-pets", "small-pet-care",
        "Whisper-quiet ball-bearing running wheel with solid non-slip track to protect delicate hamster feet during midnight sprints.",
        "/images/prod-toys-bed.jpg", ["Small Pet", "Enrichment"], False,
        {"Diameter": "17 cm", "Track": "Solid Safe Surface"},
        [("JNS-HWH-17", "17 cm Silent Wheel", 210, 399)],
    ),
    (
        "beaphar-care-plus-guinea-pig-food",
        "Beaphar Care+ Extruded Complete Guinea Pig Food (High Vitamin C)",
        "beaphar", "small-pets", "small-pet-food",
        "All-in-one extruded pellets preventing selective feeding, enriched with stabilized Vitamin C, Omega 3 & 6, and Yucca extract for odor control.",
        "/images/prod-bird-fish-food.jpg", ["Small Pet", "Vet Recommended", "Imported"], False,
        {"Pets": "Guinea Pigs", "Key Nutrient": "Stabilized Vitamin C"},
        [("BPH-GPG-250G", "250g Pack", 250, 360), ("BPH-GPG-1.5KG", "1.5 kg Pack", 1500, 1450)],
    ),
    (
        "savic-small-pet-ceramic-food-dish",
        "Savic Tip-Proof Heavy Ceramic Rabbit & Hamster Food Bowl",
        "savic", "small-pets", "small-pet-care",
        "Chew-proof, heavy-walled glazed stoneware dish that rabbits and guinea pigs cannot flip over during excited feeding times.",
        "/images/prod-toys-bed.jpg", ["Small Pet", "Accessories", "Washable"], False,
        {"Material": "Heavy Chew-Proof Ceramic", "Diameter": "13 cm"},
        [("SVC-SMD-13", "13 cm Heavy Ceramic Bowl", 380, 349)],
    ),
]


def run_mega_seed():
    rng = random.Random(2026)
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT slug, id FROM pet_types")
            pet_ids = dict(cur.fetchall())

            cur.execute("SELECT slug, id FROM categories")
            cat_ids = dict(cur.fetchall())

            for name, slug in MEGA_BRANDS:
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

            for slug, name, brand_slug, pet_slug, cat_slug, desc, img, tags, featured, specs, variants in MEGA_PRODUCTS:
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

                    # 2 to 4 Madurai shops list each variant at their own independent selling price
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
            print(f"Mega catalog added: +{added_p} products, +{added_v} variants, +{added_l} shop listings.")
            print(f"TOTALS: {tp} master products | {tv} variants | {tl} shop-priced listings | {tb} brands")
            print("By Pet:", by_pet)


if __name__ == "__main__":
    run_mega_seed()
