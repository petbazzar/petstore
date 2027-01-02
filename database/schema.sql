-- Uyimo Multi-Vendor Pet Care Marketplace Schema
-- PostgreSQL 16 / Supabase-compatible

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Users & Auth
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    phone VARCHAR(30),
    phone_verified BOOLEAN NOT NULL DEFAULT FALSE,
    verified_email VARCHAR(255),
    role VARCHAR(20) NOT NULL CHECK (role IN ('customer', 'shop_owner', 'admin')),
    default_locality VARCHAR(120) DEFAULT 'Anna Nagar, Madurai',
    default_pincode VARCHAR(10) DEFAULT '625020',
    default_lat DOUBLE PRECISION DEFAULT 9.9252,
    default_lng DOUBLE PRECISION DEFAULT 78.1490,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE UNIQUE INDEX IF NOT EXISTS users_verified_email_role
    ON users (lower(verified_email), role) WHERE verified_email IS NOT NULL;

-- 2. Pet Types & Catalog Taxonomy
CREATE TABLE IF NOT EXISTS pet_types (
    id SERIAL PRIMARY KEY,
    name VARCHAR(80) NOT NULL UNIQUE,
    slug VARCHAR(80) NOT NULL UNIQUE,
    tagline VARCHAR(180),
    image_url TEXT NOT NULL,
    display_order INT DEFAULT 0
);

CREATE TABLE IF NOT EXISTS categories (
    id SERIAL PRIMARY KEY,
    pet_type_id INT REFERENCES pet_types(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    slug VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    image_url TEXT,
    display_order INT DEFAULT 0
);

CREATE TABLE IF NOT EXISTS subcategories (
    id SERIAL PRIMARY KEY,
    category_id INT REFERENCES categories(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    slug VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS category_attributes (
    id SERIAL PRIMARY KEY,
    category_id INT REFERENCES categories(id) ON DELETE CASCADE,
    attribute_name VARCHAR(100) NOT NULL,
    attribute_type VARCHAR(40) DEFAULT 'select',
    options_json JSONB DEFAULT '[]'::jsonb
);

CREATE TABLE IF NOT EXISTS brands (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    slug VARCHAR(100) NOT NULL UNIQUE,
    country VARCHAR(80) DEFAULT 'India',
    is_featured BOOLEAN DEFAULT TRUE
);

-- 3. Centrally Managed Master Catalog
CREATE TABLE IF NOT EXISTS master_products (
    id SERIAL PRIMARY KEY,
    name VARCHAR(220) NOT NULL,
    slug VARCHAR(220) NOT NULL UNIQUE,
    brand_id INT REFERENCES brands(id),
    pet_type_id INT REFERENCES pet_types(id),
    category_id INT REFERENCES categories(id),
    subcategory_id INT REFERENCES subcategories(id),
    description TEXT NOT NULL,
    specifications_json JSONB DEFAULT '{}'::jsonb,
    image_url TEXT NOT NULL,
    tags TEXT[] DEFAULT '{}',
    is_featured BOOLEAN DEFAULT FALSE,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS product_variants (
    id SERIAL PRIMARY KEY,
    master_product_id INT NOT NULL REFERENCES master_products(id) ON DELETE CASCADE,
    sku VARCHAR(80) NOT NULL UNIQUE,
    label VARCHAR(100) NOT NULL,
    weight_grams INT DEFAULT 0,
    mrp_inr NUMERIC(10, 2) NOT NULL,
    attributes_json JSONB DEFAULT '{}'::jsonb,
    image_url TEXT,
    is_active BOOLEAN DEFAULT TRUE
);

CREATE TABLE IF NOT EXISTS product_images (
    id SERIAL PRIMARY KEY,
    master_product_id INT NOT NULL REFERENCES master_products(id) ON DELETE CASCADE,
    image_url TEXT NOT NULL,
    alt_text VARCHAR(200),
    is_primary BOOLEAN DEFAULT FALSE,
    sort_order INT DEFAULT 0
);

-- 4. Multi-Vendor Shops & Distance-Based Delivery Charges
CREATE TABLE IF NOT EXISTS shops (
    id SERIAL PRIMARY KEY,
    owner_user_id INT REFERENCES users(id),
    name VARCHAR(160) NOT NULL,
    slug VARCHAR(160) NOT NULL UNIQUE,
    description TEXT,
    address TEXT NOT NULL,
    locality VARCHAR(120) NOT NULL,
    city VARCHAR(80) DEFAULT 'Madurai',
    pincode VARCHAR(10) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    phone VARCHAR(30),
    email VARCHAR(160),
    image_url TEXT,
    rating NUMERIC(2, 1) DEFAULT 4.6,
    review_count INT DEFAULT 40,
    max_delivery_km NUMERIC(5, 1) DEFAULT 12.0,
    free_delivery_above_inr NUMERIC(10, 2) DEFAULT 1500.00,
    status VARCHAR(20) NOT NULL DEFAULT 'approved' CHECK (status IN ('pending', 'approved', 'suspended')),
    offers_products BOOLEAN NOT NULL DEFAULT TRUE,
    offers_grooming BOOLEAN NOT NULL DEFAULT FALSE,
    offers_hostel BOOLEAN NOT NULL DEFAULT FALSE,
    offers_vet BOOLEAN NOT NULL DEFAULT FALSE,
    offers_training BOOLEAN NOT NULL DEFAULT FALSE,
    offers_mating BOOLEAN NOT NULL DEFAULT FALSE,
    vet_specialization TEXT NOT NULL DEFAULT '',
    grooming_pickup_drop BOOLEAN NOT NULL DEFAULT FALSE,
    hostel_pickup_drop BOOLEAN NOT NULL DEFAULT FALSE,
    pickup_drop_per_km_inr NUMERIC(10, 2) NOT NULL DEFAULT 0,
    pet_listing_seen_at TIMESTAMPTZ,
    breed_request_seen_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS shop_service_packages (
    id SERIAL PRIMARY KEY,
    shop_id INT NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    service_type VARCHAR(30) NOT NULL CHECK (service_type IN ('grooming', 'hostel', 'vet', 'training', 'mating')),
    variant_name VARCHAR(140) NOT NULL,
    pet_types TEXT[] NOT NULL DEFAULT ARRAY['Dogs', 'Cats'],
    description TEXT NOT NULL DEFAULT '',
    price_inr NUMERIC(10, 2) NOT NULL CHECK (price_inr >= 0),
    price_on_request BOOLEAN NOT NULL DEFAULT FALSE,
    pricing_mode VARCHAR(20) NOT NULL DEFAULT 'flat' CHECK (pricing_mode IN ('flat', 'weight_band', 'hourly')),
    price_bands JSONB NOT NULL DEFAULT '[]'::jsonb,
    duration_label VARCHAR(80) NOT NULL DEFAULT '',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS service_bookings (
    id SERIAL PRIMARY KEY,
    booking_number VARCHAR(40) NOT NULL UNIQUE,
    customer_user_id INT NOT NULL REFERENCES users(id),
    shop_id INT NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    package_id INT NOT NULL REFERENCES shop_service_packages(id) ON DELETE CASCADE,
    service_type VARCHAR(30) NOT NULL,
    variant_name VARCHAR(140) NOT NULL,
    pet_type VARCHAR(40) NOT NULL,
    pet_name VARCHAR(100) NOT NULL DEFAULT '',
    booking_date DATE NOT NULL,
    time_slot VARCHAR(40) NOT NULL,
    include_pickup_drop BOOLEAN NOT NULL DEFAULT FALSE,
    distance_km NUMERIC(6, 2) NOT NULL DEFAULT 0,
    package_price_inr NUMERIC(10, 2) NOT NULL,
    pickup_drop_fee_inr NUMERIC(10, 2) NOT NULL DEFAULT 0,
    pet_weight_kg NUMERIC(5, 2),
    price_band_label VARCHAR(80) NOT NULL DEFAULT '',
    total_inr NUMERIC(10, 2) NOT NULL,
    customer_phone VARCHAR(30) NOT NULL,
    customer_address TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    status VARCHAR(30) NOT NULL DEFAULT 'requested' CHECK (status IN ('requested', 'confirmed', 'completed', 'cancelled')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS service_booking_items (
    id SERIAL PRIMARY KEY,
    booking_id INT NOT NULL REFERENCES service_bookings(id) ON DELETE CASCADE,
    package_id INT NOT NULL REFERENCES shop_service_packages(id) ON DELETE CASCADE,
    service_type VARCHAR(30) NOT NULL DEFAULT 'grooming',
    variant_name VARCHAR(140) NOT NULL,
    pet_weight_kg NUMERIC(5, 2),
    price_band_label VARCHAR(80) NOT NULL DEFAULT '',
    price_inr NUMERIC(10, 2) NOT NULL,
    sort_order INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS shop_delivery_slabs (
    id SERIAL PRIMARY KEY,
    shop_id INT NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    min_km NUMERIC(5, 1) NOT NULL,
    max_km NUMERIC(5, 1) NOT NULL,
    charge_inr NUMERIC(10, 2) NOT NULL,
    estimated_time_label VARCHAR(80) NOT NULL
);

CREATE TABLE IF NOT EXISTS shop_listings (
    id SERIAL PRIMARY KEY,
    shop_id INT NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    variant_id INT NOT NULL REFERENCES product_variants(id) ON DELETE CASCADE,
    price_inr NUMERIC(10, 2) NOT NULL,
    stock_qty INT NOT NULL DEFAULT 0,
    low_stock_threshold INT NOT NULL DEFAULT 5,
    is_active BOOLEAN DEFAULT TRUE,
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (shop_id, variant_id)
);

CREATE TABLE IF NOT EXISTS stock_movements (
    id SERIAL PRIMARY KEY,
    shop_listing_id INT NOT NULL REFERENCES shop_listings(id) ON DELETE CASCADE,
    shop_id INT NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    change_qty INT NOT NULL,
    previous_qty INT NOT NULL,
    new_qty INT NOT NULL,
    reason VARCHAR(60) NOT NULL,
    note TEXT,
    created_by INT REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 5. Custom Product Requests (Shop -> Admin Approval)
CREATE TABLE IF NOT EXISTS custom_product_requests (
    id SERIAL PRIMARY KEY,
    shop_id INT NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    submitted_by INT REFERENCES users(id),
    product_name VARCHAR(220) NOT NULL,
    brand_name VARCHAR(100) NOT NULL,
    pet_type_id INT REFERENCES pet_types(id),
    category_id INT REFERENCES categories(id),
    variant_label VARCHAR(100) NOT NULL,
    proposed_price_inr NUMERIC(10, 2) NOT NULL,
    mrp_inr NUMERIC(10, 2) NOT NULL,
    initial_stock INT NOT NULL DEFAULT 5,
    description TEXT,
    image_url TEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved_linked', 'approved_created', 'rejected')),
    linked_variant_id INT REFERENCES product_variants(id),
    admin_notes TEXT,
    reviewed_by INT REFERENCES users(id),
    created_at TIMESTAMPTZ DEFAULT NOW(),
    reviewed_at TIMESTAMPTZ
);

-- 6. Orders (COD Only)
CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    order_number VARCHAR(40) UNIQUE NOT NULL,
    customer_id INT NOT NULL REFERENCES users(id),
    shop_id INT NOT NULL REFERENCES shops(id),
    status VARCHAR(30) NOT NULL DEFAULT 'placed' CHECK (status IN ('placed', 'confirmed', 'packed', 'out_for_delivery', 'delivered', 'cancelled')),
    payment_method VARCHAR(20) NOT NULL DEFAULT 'COD',
    subtotal_inr NUMERIC(10, 2) NOT NULL,
    delivery_charge_inr NUMERIC(10, 2) NOT NULL,
    total_inr NUMERIC(10, 2) NOT NULL,
    distance_km NUMERIC(5, 2) NOT NULL DEFAULT 0,
    delivery_address TEXT NOT NULL,
    delivery_locality VARCHAR(120) NOT NULL,
    delivery_pincode VARCHAR(10) NOT NULL,
    delivery_lat DOUBLE PRECISION,
    delivery_lng DOUBLE PRECISION,
    customer_phone VARCHAR(30) NOT NULL,
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE orders ADD COLUMN IF NOT EXISTS item_cancellation_version INT NOT NULL DEFAULT 0;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_lat DOUBLE PRECISION;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_lng DOUBLE PRECISION;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_change_count INT NOT NULL DEFAULT 0;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_updated_at TIMESTAMPTZ;
ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivery_change_log JSONB NOT NULL DEFAULT '[]'::jsonb;

CREATE TABLE IF NOT EXISTS order_items (
    id SERIAL PRIMARY KEY,
    order_id INT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    shop_listing_id INT REFERENCES shop_listings(id),
    variant_id INT REFERENCES product_variants(id),
    product_name VARCHAR(220) NOT NULL,
    variant_label VARCHAR(100) NOT NULL,
    image_url TEXT,
    quantity INT NOT NULL,
    unit_price_inr NUMERIC(10, 2) NOT NULL,
    line_total_inr NUMERIC(10, 2) NOT NULL
);

CREATE TABLE IF NOT EXISTS order_item_cancellations (
    id SERIAL PRIMARY KEY,
    order_item_id INT NOT NULL REFERENCES order_items(id) ON DELETE CASCADE,
    quantity INT NOT NULL CHECK (quantity > 0),
    reason VARCHAR(60) NOT NULL,
    delivery_charge_waived_inr NUMERIC(10, 2) NOT NULL DEFAULT 0,
    created_by INT NOT NULL REFERENCES users(id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_item_cancellations_item ON order_item_cancellations(order_item_id);

-- 7. Services Directory (Pet-First Filtering)
CREATE TABLE IF NOT EXISTS services (
    id SERIAL PRIMARY KEY,
    name VARCHAR(180) NOT NULL,
    slug VARCHAR(180) NOT NULL UNIQUE,
    service_type VARCHAR(30) NOT NULL CHECK (service_type IN ('grooming', 'veterinary', 'boarding', 'training')),
    supported_pet_slugs TEXT[] NOT NULL DEFAULT '{}',
    description TEXT NOT NULL,
    address TEXT NOT NULL,
    locality VARCHAR(120) NOT NULL,
    city VARCHAR(80) DEFAULT 'Madurai',
    pincode VARCHAR(10) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    phone VARCHAR(30) NOT NULL,
    open_hours VARCHAR(100) DEFAULT '9:00 AM - 8:30 PM',
    starting_price_inr NUMERIC(10, 2) DEFAULT 499.00,
    rating NUMERIC(2, 1) DEFAULT 4.7,
    review_count INT DEFAULT 80,
    image_url TEXT NOT NULL,
    packages_json JSONB DEFAULT '[]'::jsonb,
    is_verified BOOLEAN DEFAULT TRUE
);

-- 8. My Pets (Independent Module)
CREATE TABLE IF NOT EXISTS user_pets (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    pet_type_id INT REFERENCES pet_types(id),
    breed VARCHAR(100),
    date_of_birth DATE,
    age_months INT DEFAULT 12,
    weight_kg NUMERIC(5, 2),
    gender VARCHAR(20) DEFAULT 'Male',
    is_neutered BOOLEAN DEFAULT FALSE,
    microchip_id VARCHAR(80) DEFAULT '',
    allergies TEXT DEFAULT '',
    vet_name VARCHAR(120) DEFAULT '',
    vet_phone VARCHAR(30) DEFAULT '',
    image_url TEXT,
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pet_health_records (
    id SERIAL PRIMARY KEY,
    pet_id INT NOT NULL REFERENCES user_pets(id) ON DELETE CASCADE,
    record_type VARCHAR(30) NOT NULL CHECK (record_type IN ('vaccination', 'medication', 'weight', 'appointment', 'grooming')),
    title VARCHAR(180) NOT NULL,
    due_date DATE,
    recurrence_days INT DEFAULT 0,
    notify_before_days INT DEFAULT 7,
    completed BOOLEAN DEFAULT FALSE,
    completed_at TIMESTAMPTZ,
    weight_kg NUMERIC(5, 2),
    value_text VARCHAR(80),
    notes TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 9. Platform Audit Logs
CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    actor_user_id INT REFERENCES users(id),
    actor_role VARCHAR(30),
    action VARCHAR(120) NOT NULL,
    entity_type VARCHAR(60) NOT NULL,
    entity_id INT,
    details_json JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_master_products_pet_type ON master_products(pet_type_id);
CREATE INDEX IF NOT EXISTS idx_master_products_category ON master_products(category_id);
CREATE INDEX IF NOT EXISTS idx_shop_listings_variant ON shop_listings(variant_id);
CREATE INDEX IF NOT EXISTS idx_shop_listings_shop ON shop_listings(shop_id);
CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_shop ON orders(shop_id);

-- 10. Pet Discovery & Video Marketplace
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
    male_price_inr NUMERIC(10, 2),
    female_price_inr NUMERIC(10, 2),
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
    reviewed_at TIMESTAMPTZ,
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

-- ============================================================================
-- Location discovery & delivery serviceability (see database/migrations/001)
-- ============================================================================
CREATE TABLE IF NOT EXISTS shop_delivery_settings (
    shop_id INT PRIMARY KEY REFERENCES shops(id) ON DELETE CASCADE,
    delivery_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    delivery_mode VARCHAR(10) NOT NULL DEFAULT 'radius'
        CHECK (delivery_mode IN ('radius', 'pincode', 'both')),
    min_order_inr NUMERIC(10, 2) NOT NULL DEFAULT 0,
    default_eta_label VARCHAR(80) NOT NULL DEFAULT 'Same Day',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_by_user_id INT REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS shop_serviceable_pincodes (
    id SERIAL PRIMARY KEY,
    shop_id INT NOT NULL REFERENCES shops(id) ON DELETE CASCADE,
    pincode VARCHAR(10) NOT NULL,
    is_excluded BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (shop_id, pincode)
);
CREATE INDEX IF NOT EXISTS idx_serviceable_pincodes_shop ON shop_serviceable_pincodes(shop_id);
CREATE INDEX IF NOT EXISTS idx_serviceable_pincodes_pin ON shop_serviceable_pincodes(pincode);

CREATE TABLE IF NOT EXISTS customer_addresses (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label VARCHAR(60) NOT NULL DEFAULT 'Home',
    address_line TEXT NOT NULL DEFAULT '',
    locality VARCHAR(120) NOT NULL DEFAULT '',
    city VARCHAR(80) NOT NULL DEFAULT 'Madurai',
    pincode VARCHAR(10) NOT NULL DEFAULT '',
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_customer_addresses_user ON customer_addresses(user_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_customer_addresses_default
    ON customer_addresses(user_id) WHERE is_default;

CREATE TABLE IF NOT EXISTS customer_recent_locations (
    id SERIAL PRIMARY KEY,
    user_id INT REFERENCES users(id) ON DELETE CASCADE,
    client_key VARCHAR(80),
    name VARCHAR(160) NOT NULL,
    pincode VARCHAR(10) NOT NULL DEFAULT '',
    lat DOUBLE PRECISION NOT NULL,
    lng DOUBLE PRECISION NOT NULL,
    is_gps BOOLEAN NOT NULL DEFAULT FALSE,
    last_used_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (user_id IS NOT NULL OR client_key IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS idx_recent_locations_user ON customer_recent_locations(user_id, last_used_at DESC);
CREATE INDEX IF NOT EXISTS idx_recent_locations_client ON customer_recent_locations(client_key, last_used_at DESC);

-- ============================================================================
-- First-party site analytics (see database/migrations/010_site_analytics.sql)
-- ============================================================================

CREATE TABLE IF NOT EXISTS site_events (
    id BIGSERIAL PRIMARY KEY,
    event_type VARCHAR(40) NOT NULL
      CHECK (event_type IN ('page_view', 'add_to_cart', 'checkout_started', 'contact_click')),
    portal VARCHAR(20) NOT NULL DEFAULT 'customer',
    page VARCHAR(60) NOT NULL,
    path TEXT NOT NULL,
    user_id INT REFERENCES users(id) ON DELETE SET NULL,
    visitor_key TEXT,
    meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_site_events_created ON site_events(created_at);
CREATE INDEX IF NOT EXISTS idx_site_events_type_created ON site_events(event_type, created_at);
CREATE INDEX IF NOT EXISTS idx_site_events_page_created ON site_events(page, created_at);
