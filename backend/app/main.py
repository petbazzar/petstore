from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from app.config import CORS_ORIGINS
from app.cache import cache
from app.routers import auth, storefront, shop, admin, pet_discovery, locations

app = FastAPI(
    title="Uyimo Pet Care Marketplace API",
    version="1.0.0",
    description="Multi-vendor pet care marketplace API with distance-based delivery, COD checkout, Shop Portal, and Platform Admin.",
)

app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(storefront.router)
app.include_router(shop.router)
app.include_router(admin.router)
app.include_router(pet_discovery.router)
app.include_router(locations.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "uyimo-api", "cache": cache.backend}
