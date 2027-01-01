"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  getFavoritePets,
  getPetDetail,
  getPetFilters,
  getPetsFeed,
  togglePetFavorite,
  type PetListing,
} from "./api";
import { markCacheStale, peekCache, readCache, writeCache } from "@/lib/requestCache";
import { useApp, type Locality } from "@/context/AppContext";

const PAGE_SIZE = 6;

interface FeedCacheEntry {
  pets: PetListing[];
  favIds: number[];
  hasMore: boolean;
}

export function usePetFeed(opts: {
  locality: Locality | null;
  savedOnly: boolean;
  deepLink?: { petId: string; slug: string } | null;
}) {
  const { locality, savedOnly, deepLink } = opts;
  const { shopSite } = useApp();
  const shopId = shopSite?.shop_id ?? null;
  const [species, setSpecies] = useState("");
  const feedKey = `petfeed:${locality?.lat ?? ""},${locality?.lng ?? ""}|${species}|${savedOnly}|${deepLink?.petId ?? ""}|${shopId ?? ""}`;
  const [pets, setPets] = useState<PetListing[]>(() => peekCache<FeedCacheEntry>(feedKey)?.pets ?? []);
  const [loading, setLoading] = useState(() => peekCache<FeedCacheEntry>(feedKey) === undefined);
  const [failed, setFailed] = useState(false);
  const [hasMore, setHasMore] = useState(() => peekCache<FeedCacheEntry>(feedKey)?.hasMore ?? false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [speciesList, setSpeciesList] = useState<{ slug: string; name: string }[]>(
    () => peekCache<{ slug: string; name: string }[]>(`petfilters:${shopId ?? ""}`) ?? []
  );
  const [favIds, setFavIds] = useState<Set<number>>(() => new Set(peekCache<FeedCacheEntry>(feedKey)?.favIds ?? []));
  const [favPending, setFavPending] = useState<Set<number>>(new Set());
  const [attempt, setAttempt] = useState(0);
  const seq = useRef(0);
  const petsRef = useRef<PetListing[]>(pets);
  petsRef.current = pets;
  const favIdsRef = useRef(favIds);
  favIdsRef.current = favIds;
  const hasMoreRef = useRef(hasMore);
  hasMoreRef.current = hasMore;

  useEffect(() => {
    const filtersKey = `petfilters:${shopId ?? ""}`;
    const cached = peekCache<{ slug: string; name: string }[]>(filtersKey);
    if (cached) setSpeciesList(cached);
    getPetFilters(shopId)
      .then((r) => {
        const list = r.species || [];
        setSpeciesList(list);
        writeCache(filtersKey, list);
      })
      .catch(() => {});
  }, [shopId]);

  const loadNext = useCallback(async () => {
    const res = await getPetsFeed({ species, limit: PAGE_SIZE, offset: petsRef.current.length, shopId });
    const next = (res.pets || []).filter((p) => !petsRef.current.some((x) => x.id === p.id));
    const merged = [...petsRef.current, ...next];
    const more = Boolean(res.has_more) && next.length > 0;
    setPets(merged);
    setHasMore(more);
    writeCache(feedKey, { pets: merged, favIds: [...favIdsRef.current], hasMore: more });
  }, [species, feedKey, shopId]);

  useEffect(() => {
    if (!locality) return;
    const mySeq = ++seq.current;
    const hit = peekCache<FeedCacheEntry>(feedKey);
    if (hit) {
      setPets(hit.pets);
      setHasMore(hit.hasMore);
      setFavIds(new Set(hit.favIds));
      setFailed(false);
      setLoading(false);
    } else {
      setLoading(true);
      setFailed(false);
    }
    // Fresh cache → no fetch. Stale → revalidate silently, refetching as many
    // cards as are currently shown so the restored list keeps its length.
    if (attempt === 0 && readCache(feedKey) !== undefined) return;
    const limit = Math.max(PAGE_SIZE, hit?.pets.length ?? 0);
    (async () => {
      try {
        let first: PetListing[] = [];
        let more = false;
        if (savedOnly) {
          const res = await getFavoritePets();
          first = res.pets || res.favorites || [];
        } else {
          if (deepLink?.petId) {
            try {
              const detail = await getPetDetail(deepLink.slug || "-", deepLink.petId, undefined, shopId);
              if (detail?.pet) first = [detail.pet];
            } catch {
              // deep link target missing — continue with normal feed
            }
          }
          const res = await getPetsFeed({ species, limit, offset: 0, shopId });
          first = [...first, ...(res.pets || []).filter((p) => !first.some((f) => f.id === p.id))];
          more = Boolean(res.has_more);
        }
        if (seq.current !== mySeq) return;
        const favs = first.filter((p) => p.is_favorited).map((p) => p.id);
        setPets(first);
        setHasMore(more);
        setFavIds(new Set(favs));
        writeCache(feedKey, { pets: first, favIds: favs, hasMore: more });
      } catch {
        if (seq.current === mySeq && !peekCache(feedKey)) setFailed(true);
      } finally {
        if (seq.current === mySeq) setLoading(false);
      }
    })();
  }, [locality, species, savedOnly, attempt, deepLink?.petId, deepLink?.slug, feedKey]);

  const loadMore = useCallback(async () => {
    if (!hasMore || loadingMore || loading || savedOnly) return;
    setLoadingMore(true);
    try {
      await loadNext();
    } catch {
      setHasMore(false);
    } finally {
      setLoadingMore(false);
    }
  }, [hasMore, loadingMore, loading, savedOnly, loadNext]);

  const toggleFavorite = useCallback(
    async (pet: PetListing, authed: boolean): Promise<"auth" | "ok"> => {
      if (!authed) return "auth";
      if (favPending.has(pet.id)) return "ok";
      const wasFav = favIds.has(pet.id);
      const prevCount = pet.favorites_count || 0;
      setFavPending((s) => new Set(s).add(pet.id));
      const commit = (favorited: boolean, count: number) => {
        const nextFavs = new Set(favIdsRef.current);
        if (favorited) nextFavs.add(pet.id); else nextFavs.delete(pet.id);
        const nextPets = petsRef.current.map((p) => (p.id === pet.id ? { ...p, favorites_count: count } : p));
        petsRef.current = nextPets;
        favIdsRef.current = nextFavs;
        setPets(nextPets);
        setFavIds(nextFavs);
        writeCache(feedKey, { pets: nextPets, favIds: [...nextFavs], hasMore: hasMoreRef.current });
      };
      // Other feed variants (saved view, other species) and pet-detail pages
      // hold stale favorite state — keep them renderable but force revalidation.
      markCacheStale("petfeed:");
      markCacheStale("/api/pets");
      commit(!wasFav, Math.max(0, prevCount + (wasFav ? -1 : 1)));
      try {
        const res = await togglePetFavorite(pet.id);
        commit(res.favorited, res.favorites_count);
      } catch {
        commit(wasFav, prevCount);
      } finally {
        setFavPending((s) => {
          const n = new Set(s);
          n.delete(pet.id);
          return n;
        });
      }
      return "ok";
    },
    [favIds, favPending, feedKey]
  );

  return {
    pets, loading, failed, loadingMore, species, speciesList, setSpecies,
    favIds, toggleFavorite, loadMore, retry: () => setAttempt((v) => v + 1),
  };
}
