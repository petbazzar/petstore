import os
import psycopg

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://uyimo:uyimo_dev_password@localhost:5432/uyimo",
)


def run_migration():
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            # 1. Extend shops with registered service capabilities & Grooming/Hostel pickup-drop pricing
            cur.execute("""
                ALTER TABLE shops
                  ADD COLUMN IF NOT EXISTS offers_products BOOLEAN NOT NULL DEFAULT TRUE,
                  ADD COLUMN IF NOT EXISTS offers_grooming BOOLEAN NOT NULL DEFAULT FALSE,
                  ADD COLUMN IF NOT EXISTS offers_hostel BOOLEAN NOT NULL DEFAULT FALSE,
                  ADD COLUMN IF NOT EXISTS offers_vet BOOLEAN NOT NULL DEFAULT FALSE,
                  ADD COLUMN IF NOT EXISTS offers_training BOOLEAN NOT NULL DEFAULT FALSE,
                  ADD COLUMN IF NOT EXISTS offers_mating BOOLEAN NOT NULL DEFAULT FALSE,
                  ADD COLUMN IF NOT EXISTS vet_specialization TEXT NOT NULL DEFAULT '',
                  ADD COLUMN IF NOT EXISTS grooming_pickup_drop BOOLEAN NOT NULL DEFAULT FALSE,
                  ADD COLUMN IF NOT EXISTS hostel_pickup_drop BOOLEAN NOT NULL DEFAULT FALSE,
                  ADD COLUMN IF NOT EXISTS pickup_drop_per_km_inr NUMERIC(10,2) NOT NULL DEFAULT 0;
            """)

            # 2. Create shop-owned service packages / variants table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS shop_service_packages (
                    id SERIAL PRIMARY KEY,
                    shop_id INTEGER NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
                    service_type VARCHAR(30) NOT NULL CHECK (service_type IN ('grooming', 'hostel', 'vet', 'training', 'mating')),
                    variant_name VARCHAR(140) NOT NULL,
                    pet_types TEXT[] NOT NULL DEFAULT ARRAY['Dogs', 'Cats'],
                    description TEXT NOT NULL DEFAULT '',
                    price_inr NUMERIC(10,2) NOT NULL CHECK (price_inr >= 0),
                    price_on_request BOOLEAN NOT NULL DEFAULT FALSE,
                    pricing_mode VARCHAR(20) NOT NULL DEFAULT 'flat',
                    price_bands JSONB NOT NULL DEFAULT '[]'::jsonb,
                    duration_label VARCHAR(80) NOT NULL DEFAULT '',
                    is_active BOOLEAN NOT NULL DEFAULT TRUE,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
                CREATE INDEX IF NOT EXISTS idx_shop_service_packages_shop ON shop_service_packages(shop_id);
                CREATE INDEX IF NOT EXISTS idx_shop_service_packages_type ON shop_service_packages(service_type);
            """)

            # Ensure existing tables get the new column & widened service_type list
            cur.execute("""
                ALTER TABLE shop_service_packages
                    ADD COLUMN IF NOT EXISTS price_on_request BOOLEAN NOT NULL DEFAULT FALSE;
                ALTER TABLE shop_service_packages
                    ADD COLUMN IF NOT EXISTS pricing_mode VARCHAR(20) NOT NULL DEFAULT 'flat';
                ALTER TABLE shop_service_packages
                    ADD COLUMN IF NOT EXISTS price_bands JSONB NOT NULL DEFAULT '[]'::jsonb;
                ALTER TABLE service_bookings
                    ADD COLUMN IF NOT EXISTS pet_weight_kg NUMERIC(5,2);
                ALTER TABLE service_bookings
                    ADD COLUMN IF NOT EXISTS price_band_label VARCHAR(80) NOT NULL DEFAULT '';
                ALTER TABLE shop_service_packages
                    DROP CONSTRAINT IF EXISTS shop_service_packages_service_type_check;
                ALTER TABLE shop_service_packages
                    ADD CONSTRAINT shop_service_packages_service_type_check
                    CHECK (service_type IN ('grooming', 'hostel', 'vet', 'training', 'mating'));
            """)

            # 3. Remove dummy / unregistered service providers
            cur.execute("DELETE FROM services;")

            # 4. Configure realistic registered capabilities on the 4 verified Madurai shops
            cur.execute("SELECT id, slug FROM shops ORDER BY id")
            shops = dict((slug, sid) for sid, slug in cur.fetchall())

            # Shop 1: Meenakshi Pet Mart — Products + Grooming (with Pickup/Drop) + Hostel (with Pickup/Drop)
            if "meenakshi-pet-mart" in shops:
                sid = shops["meenakshi-pet-mart"]
                cur.execute("""
                    UPDATE shops
                    SET offers_products = TRUE,
                        offers_grooming = TRUE,
                        offers_hostel = TRUE,
                        offers_vet = FALSE,
                        offers_training = FALSE,
                        grooming_pickup_drop = TRUE,
                        hostel_pickup_drop = TRUE,
                        pickup_drop_per_km_inr = 20
                    WHERE id = %s
                """, (sid,))
                cur.execute("SELECT COUNT(*) FROM shop_service_packages WHERE shop_id = %s", (sid,))
                if cur.fetchone()[0] == 0:
                    pkgs = [
                        (sid, "grooming", "Normal Bath & Brush", ["Dogs", "Cats"], "Gentle herbal bath, blow-dry, ear cleaning, nail trim & full brush-out.", 499, "45–60 mins"),
                        (sid, "grooming", "Premium Spa & Full Styling", ["Dogs", "Cats"], "Oatmeal/de-shedding spa bath, full breed haircut, paw butter, sanitary trim & cologne.", 999, "90–120 mins"),
                        (sid, "grooming", "Anti-Tick & Flea Medicated Bath", ["Dogs"], "Medicated herbal tick-removal soak, gentle blow-dry, and soothing coat conditioning.", 699, "60 mins"),
                        (sid, "hostel", "Standard Pet Hostel (Non-AC)", ["Dogs", "Cats"], "Spacious clean individual kennel, 2 walks/day, fresh water & photo updates.", 550, "Per Night"),
                        (sid, "hostel", "AC Comfort Suite Hostel", ["Dogs", "Cats"], "Air-conditioned private pet room, 3 supervised play sessions, vet-on-call & video updates.", 950, "Per Night"),
                    ]
                    cur.executemany("""
                        INSERT INTO shop_service_packages (shop_id, service_type, variant_name, pet_types, description, price_inr, duration_label)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """, pkgs)

            # Shop 2: Vaigai Paws & Claws — Products + Vet Specialist + Grooming (with Pickup/Drop)
            if "koodal-paws-and-care" in shops:
                sid = shops["koodal-paws-and-care"]
                cur.execute("""
                    UPDATE shops
                    SET offers_products = TRUE,
                        offers_grooming = TRUE,
                        offers_hostel = FALSE,
                        offers_vet = TRUE,
                        offers_training = FALSE,
                        vet_specialization = 'Dr. Karthik Raja (BVSc & AH) — General Medicine, Vaccination, Dermatology & Dental',
                        grooming_pickup_drop = TRUE,
                        hostel_pickup_drop = FALSE,
                        pickup_drop_per_km_inr = 25
                    WHERE id = %s
                """, (sid,))
                cur.execute("SELECT COUNT(*) FROM shop_service_packages WHERE shop_id = %s", (sid,))
                if cur.fetchone()[0] == 0:
                    pkgs = [
                        (sid, "vet", "General Vet Consultation", ["Dogs", "Cats", "Birds", "Small Pets"], "Complete physical checkup, temperature, weight tracking, and treatment plan.", 350, "20–30 mins"),
                        (sid, "vet", "Core Vaccination (7-in-1 / Anti-Rabies / Tricat)", ["Dogs", "Cats"], "Genuine cold-chain vaccine administration with official vaccination booklet stamp.", 650, "20 mins"),
                        (sid, "vet", "Deworming & Skin/Tick Checkup", ["Dogs", "Cats"], "Weight-based deworming consultation plus skin/ear microscopy check.", 450, "25 mins"),
                        (sid, "grooming", "Normal Grooming Package", ["Dogs", "Cats"], "Bath, blow-dry, nail clipping, eye & ear cleaning.", 549, "60 mins"),
                        (sid, "grooming", "Premium Breed Haircut & Spa", ["Dogs", "Cats"], "Full scissor/clipper styling, de-matting, blueberry facial & coat serum.", 1199, "120 mins"),
                    ]
                    cur.executemany("""
                        INSERT INTO shop_service_packages (shop_id, service_type, variant_name, pet_types, description, price_inr, duration_label)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """, pkgs)

            # Shop 3: KK Nagar Fur & Feather — Products + Grooming (Birds/Small Pets/Dogs/Cats) + Training
            if "vaigai-pet-emporium" in shops:
                sid = shops["vaigai-pet-emporium"]
                cur.execute("""
                    UPDATE shops
                    SET offers_products = TRUE,
                        offers_grooming = TRUE,
                        offers_hostel = FALSE,
                        offers_vet = FALSE,
                        offers_training = TRUE,
                        grooming_pickup_drop = TRUE,
                        hostel_pickup_drop = FALSE,
                        pickup_drop_per_km_inr = 18
                    WHERE id = %s
                """, (sid,))
                cur.execute("SELECT COUNT(*) FROM shop_service_packages WHERE shop_id = %s", (sid,))
                if cur.fetchone()[0] == 0:
                    pkgs = [
                        (sid, "grooming", "Normal Puppy / Kitten First Groom", ["Dogs", "Cats"], "Extra-gentle tear-free bath, soft brush, sanitary clean & paw trim.", 449, "45 mins"),
                        (sid, "grooming", "Premium De-Shedding Spa", ["Dogs", "Cats"], "Double-coat undercoat release treatment, conditioning mask & blowout.", 1099, "90 mins"),
                        (sid, "grooming", "Bird Wing & Nail Trim / Small Pet Nail Care", ["Birds", "Small Pets"], "Safe stress-free nail & beak check for parrots, rabbits, and guinea pigs.", 249, "20 mins"),
                        (sid, "training", "Puppy Obedience Starter (1-on-1 Session)", ["Dogs"], "Sit, stay, recall, potty habits, and positive leash-walking basics.", 699, "60 mins"),
                    ]
                    cur.executemany("""
                        INSERT INTO shop_service_packages (shop_id, service_type, variant_name, pet_types, description, price_inr, duration_label)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """, pkgs)

            # Shop 4: Thiruparankundram Pet Hub — Products + Pet Hostel (with Pickup/Drop) + Vet Specialist
            if "thirumangalam-pet-world" in shops:
                sid = shops["thirumangalam-pet-world"]
                cur.execute("""
                    UPDATE shops
                    SET offers_products = TRUE,
                        offers_grooming = FALSE,
                        offers_hostel = TRUE,
                        offers_vet = TRUE,
                        offers_training = FALSE,
                        vet_specialization = 'Dr. Priya Dharshini (MVSc) — Small Animal Clinic, Aquatic & Avian Care',
                        grooming_pickup_drop = FALSE,
                        hostel_pickup_drop = TRUE,
                        pickup_drop_per_km_inr = 22
                    WHERE id = %s
                """, (sid,))
                cur.execute("SELECT COUNT(*) FROM shop_service_packages WHERE shop_id = %s", (sid,))
                if cur.fetchone()[0] == 0:
                    pkgs = [
                        (sid, "hostel", "Garden Play Hostel — Daycare", ["Dogs"], "Full-day supervised shaded lawn play with fresh meals & nap time.", 400, "Per Day"),
                        (sid, "hostel", "Overnight AC Hostel Stay (Dogs & Cats)", ["Dogs", "Cats"], "Temperature-controlled private suite with home-style meals & daily video updates.", 850, "Per Night"),
                        (sid, "vet", "General Vet & Avian/Fish Consultation", ["Dogs", "Cats", "Birds", "Fish & Aquatics", "Small Pets"], "Clinical exam for dogs, cats, pet birds, rabbits, and aquarium health guidance.", 300, "25 mins"),
                    ]
                    cur.executemany("""
                        INSERT INTO shop_service_packages (shop_id, service_type, variant_name, pet_types, description, price_inr, duration_label)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """, pkgs)

            conn.commit()
            cur.execute("SELECT COUNT(*) FROM services")
            dummy_cnt = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM shop_service_packages")
            pkg_cnt = cur.fetchone()[0]
            print(f"Migration complete! Dummy services remaining: {dummy_cnt} | Registered shop service packages: {pkg_cnt}")


if __name__ == "__main__":
    run_migration()
