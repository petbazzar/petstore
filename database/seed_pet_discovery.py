import os
import re
import subprocess
import urllib.request
from datetime import date, timedelta
import psycopg
from dotenv import load_dotenv

load_dotenv("backend/.env")

SUPA_URL = os.environ["SUPABASE_URL"].rstrip("/")
SUPA_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY") or os.environ["SUPABASE_PUBLISHABLE_KEY"]
BUCKET = "pet-discovery-media"

DDL_SQL = """
CREATE TABLE IF NOT EXISTS breeds (
    id SERIAL PRIMARY KEY,
    pet_type_id INT NOT NULL REFERENCES pet_types(id) ON DELETE RESTRICT,
    name VARCHAR(120) NOT NULL,
    normalized_name VARCHAR(120) NOT NULL,
    slug VARCHAR(140) NOT NULL UNIQUE,
    description TEXT DEFAULT '',
    origin VARCHAR(100) DEFAULT '',
    size_category VARCHAR(40) DEFAULT '',
    reference_image_url TEXT DEFAULT '',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (pet_type_id, normalized_name)
);

CREATE TABLE IF NOT EXISTS breed_requests (
    id SERIAL PRIMARY KEY,
    shop_id INT NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    pet_type_id INT NOT NULL REFERENCES pet_types(id) ON DELETE RESTRICT,
    proposed_name VARCHAR(120) NOT NULL,
    normalized_name VARCHAR(120) NOT NULL,
    description TEXT DEFAULT '',
    reference_image_url TEXT DEFAULT '',
    reason TEXT DEFAULT '',
    status VARCHAR(30) NOT NULL DEFAULT 'pending'
      CHECK (status IN ('pending', 'approved', 'rejected', 'clarification_requested')),
    admin_notes TEXT DEFAULT '',
    created_breed_id INT REFERENCES breeds(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pet_listings (
    id SERIAL PRIMARY KEY,
    shop_id INT NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    pet_type_id INT NOT NULL REFERENCES pet_types(id) ON DELETE RESTRICT,
    breed_id INT NOT NULL REFERENCES breeds(id) ON DELETE RESTRICT,
    slug VARCHAR(180) NOT NULL,
    pet_name VARCHAR(120) DEFAULT '',
    age_months NUMERIC(5, 1) NOT NULL DEFAULT 2,
    date_of_birth DATE,
    gender VARCHAR(20) NOT NULL CHECK (gender IN ('Male', 'Female', 'Pair', 'Unknown')),
    color VARCHAR(80) DEFAULT '',
    description TEXT DEFAULT '',
    price_inr NUMERIC(10, 2),
    price_type VARCHAR(30) NOT NULL DEFAULT 'fixed'
      CHECK (price_type IN ('fixed', 'negotiable', 'contact_for_price')),
    availability_status VARCHAR(30) NOT NULL DEFAULT 'available'
      CHECK (availability_status IN ('available', 'reserved', 'sold', 'archived')),
    approval_status VARCHAR(30) NOT NULL DEFAULT 'pending_approval'
      CHECK (approval_status IN ('draft', 'pending_approval', 'approved', 'published', 'rejected', 'modifications_requested', 'suspended')),
    admin_review_notes TEXT DEFAULT '',
    vaccination_details TEXT DEFAULT '',
    deworming_details TEXT DEFAULT '',
    vet_exam_details TEXT DEFAULT '',
    health_certificate_url TEXT DEFAULT '',
    health_verified_by_platform BOOLEAN NOT NULL DEFAULT FALSE,
    mother_name VARCHAR(100) DEFAULT '',
    mother_description TEXT DEFAULT '',
    father_name VARCHAR(100) DEFAULT '',
    father_description TEXT DEFAULT '',
    show_shop_phone BOOLEAN NOT NULL DEFAULT TRUE,
    whatsapp_number VARCHAR(30) DEFAULT '',
    views_count INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pet_listing_media (
    id SERIAL PRIMARY KEY,
    listing_id INT NOT NULL REFERENCES pet_listings(id) ON DELETE CASCADE,
    media_category VARCHAR(30) NOT NULL DEFAULT 'OTHER'
      CHECK (media_category IN ('MAIN_VIDEO', 'PET_PHOTO', 'PLAYING_VIDEO', 'MOTHER_PHOTO', 'MOTHER_VIDEO', 'FATHER_PHOTO', 'FATHER_VIDEO', 'OTHER')),
    media_type VARCHAR(20) NOT NULL DEFAULT 'image'
      CHECK (media_type IN ('video', 'image', 'document')),
    url TEXT NOT NULL,
    thumbnail_url TEXT DEFAULT '',
    storage_path TEXT DEFAULT '',
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    display_order INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pet_enquiries (
    id SERIAL PRIMARY KEY,
    listing_id INT NOT NULL REFERENCES pet_listings(id) ON DELETE CASCADE,
    shop_id INT NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    customer_user_id INT REFERENCES users(id) ON DELETE SET NULL,
    customer_name VARCHAR(120) NOT NULL,
    customer_phone VARCHAR(30) NOT NULL,
    customer_email VARCHAR(160) DEFAULT '',
    message TEXT NOT NULL DEFAULT '',
    status VARCHAR(30) NOT NULL DEFAULT 'new'
      CHECK (status IN ('new', 'contacted', 'closed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_pet_listings_discovery ON pet_listings(approval_status, availability_status, pet_type_id, breed_id);
CREATE INDEX IF NOT EXISTS idx_pet_listings_shop ON pet_listings(shop_id);
CREATE INDEX IF NOT EXISTS idx_pet_listing_media_listing ON pet_listing_media(listing_id);
"""

BREED_SEEDS = [
    # Dogs (slug: dogs)
    ("dogs", "Labrador Retriever", "Friendly, outgoing family companion dog popular across India.", "Canada / UK", "Large"),
    ("dogs", "Siberian Husky", "Energetic double-coated sled dog with striking eyes and playful nature.", "Siberia", "Medium-Large"),
    ("dogs", "Golden Retriever", "Gentle, intelligent, and devoted family retriever.", "Scotland", "Large"),
    ("dogs", "German Shepherd", "Loyal, confident working and guard dog.", "Germany", "Large"),
    ("dogs", "Shih Tzu", "Affectionate small apartment companion with flowing coat.", "Tibet / China", "Small"),
    ("dogs", "Beagle", "Merry, curious scent hound great with children.", "England", "Small-Medium"),
    ("dogs", "Pug", "Charming, low-shedding lap dog suited to indoor living.", "China", "Small"),
    ("dogs", "Pomeranian", "Lively, fluffy toy spitz with bold personality.", "Germany / Poland", "Toy"),
    ("dogs", "Rottweiler", "Steady, protective guardian breed.", "Germany", "Large"),
    ("dogs", "Doberman Pinscher", "Sleek, alert, and highly trainable companion.", "Germany", "Large"),
    ("dogs", "Rajapalayam", "Graceful native Tamil Nadu sighthound prized for loyalty.", "Tamil Nadu, India", "Large"),
    ("dogs", "Chippiparai", "Agile, heat-tolerant native Madurai sighthound.", "Tamil Nadu, India", "Medium-Large"),
    ("dogs", "Cocker Spaniel", "Sweet-natured sporting spaniel with silky ears.", "England", "Medium"),
    ("dogs", "French Bulldog", "Playful, quiet, compact urban companion.", "France / England", "Small"),
    ("dogs", "Toy Poodle", "Hypoallergenic, curly-coated, highly intelligent toy dog.", "Germany / France", "Toy"),
    ("dogs", "Lhasa Apso", "Alert, independent apartment dog with long coat.", "Tibet", "Small"),
    # Cats (slug: cats)
    ("cats", "Persian", "Plush long-haired indoor cat known for calm, sweet temperament.", "Iran (Persia)", "Medium"),
    ("cats", "British Shorthair", "Chunky, plush-coated easygoing companion cat.", "United Kingdom", "Medium-Large"),
    ("cats", "Ragdoll", "Docile, blue-eyed semi-longhair cat that loves being held.", "USA", "Large"),
    ("cats", "Siamese", "Vocal, social, sleek colourpoint cat.", "Thailand", "Medium"),
    ("cats", "Maine Coon", "Gentle giant cat with tufted ears and bushy tail.", "USA", "Large"),
    ("cats", "Bengal", "Athletic, spotted leopard-like energetic indoor cat.", "USA", "Medium"),
    ("cats", "Scottish Fold", "Sweet-faced companion cat with signature folded ears.", "Scotland", "Medium"),
    ("cats", "Indian Billi", "Hardy, affectionate native Indian domestic shorthair.", "India", "Medium"),
    # Birds (slug: birds)
    ("birds", "Budgerigar", "Colourful, cheerful parakeet ideal for first-time bird parents.", "Australia", "Small"),
    ("birds", "Cockatiel", "Gentle crested parrot that loves whistling and shoulder time.", "Australia", "Small-Medium"),
    ("birds", "Lovebird", "Vibrant, affectionate social parrot often kept in pairs.", "Africa", "Small"),
    ("birds", "Sun Conure", "Bright golden-orange playful companion conure.", "South America", "Medium"),
    ("birds", "African Grey Parrot", "Highly intelligent talking parrot.", "Central Africa", "Medium-Large"),
    # Fish (slug: fish)
    ("fish", "Betta Splendens", "Vibrant flowing-fin Siamese fighting fish.", "Southeast Asia", "Small"),
    ("fish", "Flowerhorn Cichlid", "Interactive ornamental cichlid with signature kok head.", "Malaysia / Thailand", "Large"),
    ("fish", "Oranda Goldfish", "Peaceful fancy goldfish with flowing fins.", "China / Japan", "Medium"),
    ("fish", "Koi Carp", "Colourful pond and large-tank ornamental carp.", "Japan", "Large"),
    # Small Pets (slug: small-pets)
    ("small-pets", "Holland Lop Rabbit", "Compact lop-eared bunny with friendly personality.", "Netherlands", "Small"),
    ("small-pets", "Dutch Rabbit", "Classic bi-colour gentle pet rabbit.", "Netherlands / UK", "Small"),
    ("small-pets", "Syrian Hamster", "Golden solitary pocket pet easy to tame.", "Syria", "Tiny"),
    ("small-pets", "Abyssinian Guinea Pig", "Social rosette-coated cavy that loves fresh veggies.", "South America", "Small"),
]


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def upload_file(local_path: str, storage_path: str, content_type: str) -> str:
    with open(local_path, "rb") as f:
        data = f.read()
    req = urllib.request.Request(
        f"{SUPA_URL}/storage/v1/object/{BUCKET}/{storage_path}",
        data=data,
        method="POST",
        headers={
            "apikey": SUPA_KEY,
            "Authorization": f"Bearer {SUPA_KEY}",
            "Content-Type": content_type,
            "x-upsert": "true",
        },
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        assert r.status in (200, 201)
    return f"{SUPA_URL}/storage/v1/object/public/{BUCKET}/{storage_path}"


def make_showcase_video_from_image(img_path: str, out_mp4: str):
    """Create a smooth 6-second vertical 540x960 Ken-Burns showcase MP4 from a high-res photo."""
    cmd = [
        "ffmpeg", "-y", "-loop", "1", "-i", img_path,
        "-vf", "scale=720:1280:force_original_aspect_ratio=increase,crop=540:960,zoompan=z='min(zoom+0.0018,1.18)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=150:s=540x960:fps=25,format=yuv420p",
        "-t", "6", "-c:v", "libx264", "-movflags", "+faststart", "-pix_fmt", "yuv420p",
        out_mp4,
    ]
    subprocess.run(cmd, check=True, capture_output=True)


def main():
    # 1. Upload the 3 real user videos + thumbnails to Supabase Storage
    os.makedirs(r"C:\Users\Administrator\tmp_vid_frames", exist_ok=True)

    user_media = {
        "persian": {
            "video_local": r"C:\Users\Administrator\attachments\ec610abf-d5e5-4e66-91c0-d21c9b33fc1a\WhatsApp_Video_2026-12-18_at_11.01.31_PM.mp4",
            "thumb_local": r"C:\Users\Administrator\tmp_vid_frames\vid1_a.jpg",
            "photo2_local": r"C:\Users\Administrator\tmp_vid_frames\vid1_b.jpg",
        },
        "husky": {
            "video_local": r"C:\Users\Administrator\attachments\511143be-5941-4e9b-a8b4-ec0f3001ae04\WhatsApp_Video_2026-12-18_at_11.24.51_PM.mp4",
            "thumb_local": r"C:\Users\Administrator\tmp_vid_frames\vid2_a.jpg",
            "photo2_local": r"C:\Users\Administrator\tmp_vid_frames\vid2_b.jpg",
        },
        "labrador": {
            "video_local": r"C:\Users\Administrator\attachments\73c91fc4-1b23-48b3-933e-205f951e87d8\WhatsApp_Video_2026-12-18_at_11.01.44_PM.mp4",
            "thumb_local": r"C:\Users\Administrator\tmp_vid_frames\vid3_a.jpg",
            "photo2_local": r"C:\Users\Administrator\tmp_vid_frames\vid3_b.jpg",
        },
    }

    uploaded = {}
    for key, paths in user_media.items():
        print(f"Uploading user video & thumbs for {key} to Supabase Storage...")
        vid_url = upload_file(paths["video_local"], f"seeded/{key}-main.mp4", "video/mp4")
        thumb_url = upload_file(paths["thumb_local"], f"seeded/{key}-thumb.jpg", "image/jpeg")
        photo2_url = upload_file(paths["photo2_local"], f"seeded/{key}-photo2.jpg", "image/jpeg")
        uploaded[key] = {"video": vid_url, "thumb": thumb_url, "photo2": photo2_url}

    # 2. Generate 3 additional breed showcase vertical videos from local pet photos & upload to Supabase Storage
    extra_breeds = [
        ("golden", r"C:\Users\Administrator\repos\pawbazaar\frontend\public\images\pet-dog.jpg"),
        ("cockatiel", r"C:\Users\Administrator\repos\pawbazaar\frontend\public\images\pet-bird.jpg"),
        ("rabbit", r"C:\Users\Administrator\repos\pawbazaar\frontend\public\images\pet-small.jpg"),
    ]
    for key, img_path in extra_breeds:
        out_mp4 = os.path.join(r"C:\Users\Administrator\tmp_vid_frames", f"{key}-showcase.mp4")
        print(f"Generating vertical showcase video for {key} & uploading to Supabase Storage...")
        make_showcase_video_from_image(img_path, out_mp4)
        vid_url = upload_file(out_mp4, f"seeded/{key}-main.mp4", "video/mp4")
        thumb_url = upload_file(img_path, f"seeded/{key}-thumb.jpg", "image/jpeg")
        uploaded[key] = {"video": vid_url, "thumb": thumb_url, "photo2": thumb_url}

    # 3. Apply DDL + Seed Breeds + Seed Pet Listings on Supabase AND Local Postgres
    dsns = [
        ("Supabase", os.environ["DATABASE_URL"]),
        ("Local", "postgresql://pawbazaar:pawbazaar_dev_password@localhost:5432/pawbazaar"),
    ]

    for label, dsn in dsns:
        with psycopg.connect(dsn, prepare_threshold=None) as conn:
            with conn.cursor() as cur:
                cur.execute(DDL_SQL)
                cur.execute("SELECT id, slug FROM pet_types")
                pt_map = {slug: pid for pid, slug in cur.fetchall()}

                # Seed breeds idempotently
                breed_map = {}
                for pt_slug, bname, desc, origin, size in BREED_SEEDS:
                    pt_id = pt_map.get(pt_slug)
                    if not pt_id:
                        continue
                    norm = bname.strip().lower()
                    bslug = slugify(f"{pt_slug}-{bname}")
                    cur.execute(
                        """
                        INSERT INTO breeds (pet_type_id, name, normalized_name, slug, description, origin, size_category)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (pet_type_id, normalized_name) DO UPDATE SET description = EXCLUDED.description
                        RETURNING id
                        """,
                        (pt_id, bname, norm, bslug, desc, origin, size),
                    )
                    breed_map[bname] = (cur.fetchone()[0], pt_id)

                # Skip listing seed if already seeded
                cur.execute("SELECT COUNT(*) FROM pet_listings")
                if cur.fetchone()[0] == 0:
                    today = date.today()
                    listings_to_seed = [
                        {
                            "shop_id": 1,  # Meenakshi Pet Mart (Anna Nagar)
                            "breed": "Persian",
                            "slug": "fluffy-persian-kittens-litter",
                            "pet_name": "Snowbell & Calico Trio",
                            "age_months": 2.0,
                            "dob": today - timedelta(days=62),
                            "gender": "Female",
                            "color": "Pure White & Bicolor",
                            "description": "Adorable home-raised punch-face Persian kittens, litter trained, playful, eating Royal Canin Mother & Babycat dry and wet food.",
                            "price_inr": 14500,
                            "price_type": "negotiable",
                            "availability_status": "available",
                            "approval_status": "published",
                            "vaccination_details": "First Tricat (FVRCP) vaccine scheduled at 8 weeks; vet health card included.",
                            "deworming_details": "Dewormed twice at 4 & 6 weeks (Drontal Cat suspension).",
                            "vet_exam_details": "Checked by Dr. Karthik (Anna Nagar Vet Clinic) — clear eyes, healthy coat, active appetite.",
                            "health_verified_by_platform": True,
                            "mother_name": "Luna (Triple-Coat White Persian)",
                            "mother_description": "Calm indoor pure white doll-face Persian, 3.8 kg, fully vaccinated.",
                            "father_name": "Leo (Silver Tabby Persian)",
                            "father_description": "Show-quality plush coat Persian stud, 4.5 kg.",
                            "whatsapp_number": "919842100001",
                            "media_key": "persian",
                        },
                        {
                            "shop_id": 2,  # Koodal Paws & Care (KK Nagar)
                            "breed": "Siberian Husky",
                            "slug": "siberian-husky-woolly-coat-puppies",
                            "pet_name": "Storm & Glacier",
                            "age_months": 2.0,
                            "dob": today - timedelta(days=58),
                            "gender": "Male",
                            "color": "Black & White / Wolf Grey",
                            "description": "Heavy-bone woolly-coat Siberian Husky puppies with striking markings, raised in AC home environment in KK Nagar, Madurai.",
                            "price_inr": 32000,
                            "price_type": "negotiable",
                            "availability_status": "available",
                            "approval_status": "published",
                            "vaccination_details": "Puppy DP + 9-in-1 first shot completed with stamped vet booklet.",
                            "deworming_details": "Dewormed every 15 days from week 3.",
                            "vet_exam_details": "Cleared general physical, hip mobility & heart auscultation.",
                            "health_verified_by_platform": True,
                            "mother_name": "Freya (Grey & White Siberian Husky)",
                            "mother_description": "Friendly KCI-lineage dam, 21 kg, blue-eyed.",
                            "father_name": "Thor (Black & White Woolly Husky)",
                            "father_description": "Heavy-coat champion line sire, 25 kg.",
                            "whatsapp_number": "919842100002",
                            "media_key": "husky",
                        },
                        {
                            "shop_id": 3,  # Vaigai Pet Emporium (Bypass Road)
                            "breed": "Labrador Retriever",
                            "slug": "heavy-bone-cream-labrador-puppy",
                            "pet_name": "Biscuit",
                            "age_months": 1.8,
                            "dob": today - timedelta(days=54),
                            "gender": "Male",
                            "color": "Cream / Fawn",
                            "description": "Chunky English-type cream Labrador Retriever puppy with broad head, otter tail, and super gentle family temperament.",
                            "price_inr": 16500,
                            "price_type": "fixed",
                            "availability_status": "available",
                            "approval_status": "published",
                            "vaccination_details": "First Puppy DP vaccination completed with record card.",
                            "deworming_details": "Dewormed at 3, 5 & 7 weeks with Kiwof Puppy.",
                            "vet_exam_details": "Vet-certified healthy weight (4.6 kg), clean ears and bright eyes.",
                            "health_verified_by_platform": False,
                            "mother_name": "Honey (Yellow Labrador)",
                            "mother_description": "Gentle family Labrador, 27 kg.",
                            "father_name": "Bruno Sr. (Show-line Cream Labrador)",
                            "father_description": "Broad-chest English Labrador, 34 kg.",
                            "whatsapp_number": "919842100003",
                            "media_key": "labrador",
                        },
                        {
                            "shop_id": 1,  # Meenakshi Pet Mart
                            "breed": "Golden Retriever",
                            "slug": "golden-retriever-family-puppy",
                            "pet_name": "Sunny",
                            "age_months": 2.5,
                            "dob": today - timedelta(days=75),
                            "gender": "Female",
                            "color": "Light Golden",
                            "description": "Playful, socialized Golden Retriever puppy weaned on Royal Canin Maxi Puppy. Great with kids and first-time dog parents.",
                            "price_inr": None,  # Demonstrates optional price -> "Contact shop for price"
                            "price_type": "contact_for_price",
                            "availability_status": "available",
                            "approval_status": "published",
                            "vaccination_details": "Puppy DP + First DHPPi completed.",
                            "deworming_details": "Up to date (every 2 weeks).",
                            "vet_exam_details": "Healthy coat, teeth, and joints checked.",
                            "health_verified_by_platform": True,
                            "mother_name": "Bella",
                            "mother_description": "Sweet golden-coat dam, 26 kg.",
                            "father_name": "Max",
                            "father_description": "Calm golden retriever sire, 31 kg.",
                            "whatsapp_number": "919842100001",
                            "media_key": "golden",
                        },
                        {
                            "shop_id": 4,  # Thirumangalam Pet World
                            "breed": "Cockatiel",
                            "slug": "hand-tamed-lutino-cockatiel",
                            "pet_name": "Kiki",
                            "age_months": 4.0,
                            "dob": today - timedelta(days=120),
                            "gender": "Male",
                            "color": "Lutino Yellow & Orange Cheek",
                            "description": "Hand-tamed friendly Lutino Cockatiel that steps up on fingers, whistles tunes, and eats seed mix + sprouted grains.",
                            "price_inr": 3500,
                            "price_type": "fixed",
                            "availability_status": "available",
                            "approval_status": "published",
                            "vaccination_details": "Avian wellness & mite-free check completed.",
                            "deworming_details": "Avian deworming completed at 3 months.",
                            "vet_exam_details": "Bright plumage, clear nares, healthy beak.",
                            "health_verified_by_platform": False,
                            "mother_name": "",
                            "mother_description": "",
                            "father_name": "",
                            "father_description": "",
                            "whatsapp_number": "919842100004",
                            "media_key": "cockatiel",
                        },
                        {
                            "shop_id": 2,  # Koodal Paws & Care
                            "breed": "Holland Lop Rabbit",
                            "slug": "holland-lop-bunny-pair",
                            "pet_name": "Mochi",
                            "age_months": 3.0,
                            "dob": today - timedelta(days=90),
                            "gender": "Female",
                            "color": "Cream & Fawn",
                            "description": "Gentle indoor Holland Lop bunny accustomed to Timothy hay, leafy greens, and litter tray.",
                            "price_inr": 2200,
                            "price_type": "negotiable",
                            "availability_status": "available",
                            "approval_status": "published",
                            "vaccination_details": "Healthy exotic vet check completed.",
                            "deworming_details": "Preventive checkup completed.",
                            "vet_exam_details": "Proper incisor alignment and clean ears.",
                            "health_verified_by_platform": False,
                            "mother_name": "",
                            "mother_description": "",
                            "father_name": "",
                            "father_description": "",
                            "whatsapp_number": "919842100002",
                            "media_key": "rabbit",
                        },
                    ]

                    for item in listings_to_seed:
                        breed_id, pt_id = breed_map[item["breed"]]
                        cur.execute(
                            """
                            INSERT INTO pet_listings (
                                shop_id, pet_type_id, breed_id, slug, pet_name, age_months, date_of_birth,
                                gender, color, description, price_inr, price_type, availability_status,
                                approval_status, vaccination_details, deworming_details, vet_exam_details,
                                health_verified_by_platform, mother_name, mother_description,
                                father_name, father_description, show_shop_phone, whatsapp_number
                            )
                            VALUES (
                                %s, %s, %s, %s, %s, %s, %s,
                                %s, %s, %s, %s, %s, %s,
                                %s, %s, %s, %s,
                                %s, %s, %s,
                                %s, %s, TRUE, %s
                            )
                            RETURNING id
                            """,
                            (
                                item["shop_id"], pt_id, breed_id, item["slug"], item["pet_name"],
                                item["age_months"], item["dob"], item["gender"], item["color"],
                                item["description"], item["price_inr"], item["price_type"],
                                item["availability_status"], item["approval_status"],
                                item["vaccination_details"], item["deworming_details"], item["vet_exam_details"],
                                item["health_verified_by_platform"], item["mother_name"], item["mother_description"],
                                item["father_name"], item["father_description"], item["whatsapp_number"],
                            ),
                        )
                        lid = cur.fetchone()[0]
                        m = uploaded[item["media_key"]]
                        cur.execute(
                            """
                            INSERT INTO pet_listing_media (listing_id, media_category, media_type, url, thumbnail_url, storage_path, is_primary, display_order)
                            VALUES (%s, 'MAIN_VIDEO', 'video', %s, %s, %s, TRUE, 1),
                                   (%s, 'PET_PHOTO', 'image', %s, %s, %s, FALSE, 2),
                                   (%s, 'PET_PHOTO', 'image', %s, %s, %s, FALSE, 3)
                            """,
                            (
                                lid, m["video"], m["thumb"], f"seeded/{item['media_key']}-main.mp4",
                                lid, m["thumb"], m["thumb"], f"seeded/{item['media_key']}-thumb.jpg",
                                lid, m["photo2"], m["photo2"], f"seeded/{item['media_key']}-photo2.jpg",
                            ),
                        )

                conn.commit()
                cur.execute("SELECT COUNT(*) FROM breeds")
                bc = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM pet_listings")
                lc = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM pet_listing_media")
                mc = cur.fetchone()[0]
                print(f"[{label}] Breeds: {bc}, Pet Listings: {lc}, Media Items: {mc}")


if __name__ == "__main__":
    main()
