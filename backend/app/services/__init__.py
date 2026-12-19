# Reusable domain services for location discovery & delivery serviceability.
#
# Modules:
#   tables           - idempotent DDL provisioning + PostGIS detection
#   serviceability   - ServiceabilityService: per-shop deliverability decision
#   discovery        - ShopDiscoveryService: all shops enriched + prioritized
#   addresses        - AddressService: saved addresses & recent locations
#   delivery_config  - DeliveryConfigurationService: shop/admin delivery config
