-- seed_kiriba_pets_services.sql
-- Enables Grooming, Pet Hostel, Training and Mating/Stud capabilities for the
-- production shop "Kiriba Pets" and seeds meaningful service variants.
--
-- Prices are intentionally left as price_on_request = TRUE (shown as
-- "On Request" on the storefront) so the owner can set real rates later from
-- the Shop Portal > Services tab, or via PATCH /api/shop/service-packages/{id}.
--
-- Run against the production database:
--   psql "$DATABASE_URL" -f database/seed_kiriba_pets_services.sql
--
-- Idempotent: re-running updates the shop flags but never duplicates variants.
-- Storefront cache TTL is ~120s, so changes appear within a couple of minutes.

DO $$
DECLARE
    v_shop_id INT;
BEGIN
    SELECT id INTO v_shop_id
    FROM shops
    WHERE slug = 'madurai-kiruba-pets' OR name ILIKE '%kiruba pets%'
    ORDER BY id
    LIMIT 1;

    IF v_shop_id IS NULL THEN
        RAISE EXCEPTION 'Shop "Madurai Kiruba Pets" not found - check shops.slug/name';
    END IF;

    -- 1. Enable registered service capabilities on the shop.
    --    (Pickup & drop stays off; enable per-km pricing in the portal if needed.)
    UPDATE shops
    SET offers_grooming = TRUE,
        offers_hostel   = TRUE,
        offers_training = TRUE,
        offers_mating   = TRUE
    WHERE id = v_shop_id;

    -- 2. Seed service variants (skip any already present by name).
    INSERT INTO shop_service_packages
        (shop_id, service_type, variant_name, pet_types, description, price_inr, price_on_request, duration_label)
    SELECT v_shop_id, s.service_type, s.variant_name, s.pet_types, s.description, 0, TRUE, s.duration_label
    FROM (VALUES
        -- Grooming
        ('grooming', 'Normal Bath & Brush',              ARRAY['Dogs','Cats'], 'Herbal bath, blow-dry, ear cleaning, nail trim & full brush-out.',                        '45-60 mins'),
        ('grooming', 'Premium Spa & Full Styling',       ARRAY['Dogs','Cats'], 'De-shedding spa bath, breed haircut, paw butter, sanitary trim & cologne.',               '90-120 mins'),
        ('grooming', 'Anti-Tick & Flea Medicated Bath',  ARRAY['Dogs'],        'Medicated tick/flea soak, gentle blow-dry & soothing coat conditioning.',                 '60 mins'),
        -- Pet Hostel / Boarding
        ('hostel',   'Day Boarding (Daycare)',           ARRAY['Dogs','Cats'], 'Supervised day stay with play sessions, fresh water, meals & photo updates.',             'Per Day'),
        ('hostel',   'Standard Overnight Boarding',      ARRAY['Dogs','Cats'], 'Clean individual kennel, 2 walks/day, home-style meals & photo updates.',                 'Per Night'),
        ('hostel',   'AC Comfort Suite',                 ARRAY['Dogs','Cats'], 'Air-conditioned private room, supervised play, vet-on-call & daily video updates.',       'Per Night'),
        -- Pet Training
        ('training', 'Puppy Obedience Basics (1-on-1)',  ARRAY['Dogs'],        'Sit, stay, recall, potty habits & positive leash-walking basics.',                        '60 mins'),
        ('training', 'Basic Obedience Course',           ARRAY['Dogs'],        'Multi-session course covering commands, socialization & household manners.',              'Per Course'),
        ('training', 'Behaviour Correction Session',     ARRAY['Dogs'],        'Targeted session for leash pulling, jumping & reactivity triggers.',                      '60 mins'),
        -- Mating / Stud
        ('mating',   'Stud Service (Pedigree Mating)',   ARRAY['Dogs'],        'Healthy pedigree stud available for mating; breed, health checks & terms discussed on enquiry.', 'Per Mating')
    ) AS s(service_type, variant_name, pet_types, description, duration_label)
    WHERE NOT EXISTS (
        SELECT 1 FROM shop_service_packages p
        WHERE p.shop_id = v_shop_id
          AND p.service_type = s.service_type
          AND p.variant_name = s.variant_name
    );

    RAISE NOTICE 'Kiriba Pets services enabled & seeded for shop_id=%', v_shop_id;
END $$;
