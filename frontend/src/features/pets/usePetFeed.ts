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
import type { Locality } from "@/context/AppContext";

const PAGE_SIZE = 6;

export function usePetFeed(opts: {
  locality: Locality | null;
  savedOnly: boolean;
  deepLink?: { petId: string; slug: string } | null;
}) {
  const { locality, savedOnly, deepLink } = opts;
  const [pets, setPets] = useState<PetListing[]>([]);
  const [loading, setLoading] = useState(true);
  const [failed, setFailed] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);
  const [species, setSpecies] = useState("");
  const [speciesList, setSpeciesList] = useState<{ slug: string; name: string }[]>([]);
  const [favIds, setFavIds] = useState<Set<number>>(new Set());
  const [favPending, setFavPending] = useState<Set<number>>(new Set());
  const [attempt, setAttempt] = useState(0);
  const seq = useRef(0);
  const petsRef = useRef<PetListing[]>([]);
  petsRef.current = pets;

  useEffect(() => {
    getPetFilters()
      .then((r) => setSpeciesList(r.species || []))
      .catch(() => {});
  }, []);

  const loadNext = useCallback(async () => {
    const res = await getPetsFeed({ species, limit: PAGE_SIZE, offset: petsRef.current.length });
    const next = (res.pets || []).filter((p) => !petsRef.current.some((x) => x.id === p.id));
    setPets((prev) => [...prev, ...next]);
    setHasMore(Boolean(res.has_more) && next.length > 0);
  }, [species]);

  useEffect(() => {
    if (!locality) return;
    const mySeq = ++seq.current;
    setLoading(true);
    setFailed(false);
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
              const detail = await getPetDetail(deepLink.slug || "-", deepLink.petId);
              if (detail?.pet) first = [detail.pet];
            } catch {
              // deep link target missing — continue with normal feed
            }
          }
          const res = await getPetsFeed({ species, limit: PAGE_SIZE, offset: 0 });
          first = [...first, ...(res.pets || []).filter((p) => !first.some((f) => f.id === p.id))];
          more = Boolean(res.has_more);
        }
        if (seq.current !== mySeq) return;
        setPets(first);
        setHasMore(more);
        setFavIds(new Set(first.filter((p) => p.is_favorited).map((p) => p.id)));
      } catch {
        if (seq.current === mySeq) setFailed(true);
      } finally {
        if (seq.current === mySeq) setLoading(false);
      }
    })();
  }, [locality, species, savedOnly, attempt, deepLink?.petId, deepLink?.slug]);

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
      setFavIds((s) => {
        const n = new Set(s);
        if (wasFav) n.delete(pet.id); else n.add(pet.id);
        return n;
      });
      setPets((prev) => prev.map((p) => (p.id === pet.id ? { ...p, favorites_count: Math.max(0, prevCount + (wasFav ? -1 : 1)) } : p)));
      try {
        const res = await togglePetFavorite(pet.id);
        setFavIds((s) => {
          const n = new Set(s);
          if (res.favorited) n.add(pet.id); else n.delete(pet.id);
          return n;
        });
        setPets((prev) => prev.map((p) => (p.id === pet.id ? { ...p, favorites_count: res.favorites_count } : p)));
      } catch {
        setFavIds((s) => {
          const n = new Set(s);
          if (wasFav) n.add(pet.id); else n.delete(pet.id);
          return n;
        });
        setPets((prev) => prev.map((p) => (p.id === pet.id ? { ...p, favorites_count: prevCount } : p)));
      } finally {
        setFavPending((s) => {
          const n = new Set(s);
          n.delete(pet.id);
          return n;
        });
      }
      return "ok";
    },
    [favIds, favPending]
  );

  return {
    pets, loading, failed, loadingMore, species, speciesList, setSpecies,
    favIds, toggleFavorite, loadMore, retry: () => setAttempt((v) => v + 1),
  };
}
