"""Sélection adaptative des questions d'un événement (module pur).

Priorités :

1. **Révisions dues** (répétition espacée), les plus en retard et les plus
   difficiles d'abord — en laissant au moins une place à la nouveauté ;
2. **Nouvelles questions** au niveau de travail de chaque domaine, en
   privilégiant les domaines les plus faibles et en évitant deux questions
   du même domaine dans un même événement ;
3. **Défi** : si la réussite récente au niveau de travail est élevée, une
   question du niveau supérieur peut être proposée (apprentissage progressif) ;
   si elle est faible, on redescend d'un niveau pour consolider.
"""
from __future__ import annotations

import datetime as dt
import random
from dataclasses import dataclass, field
from typing import Iterable, Mapping, Sequence

from cybermind.learning.srs import ReviewState


@dataclass(frozen=True)
class Candidate:
    id: str
    domain: str
    level: int
    subdomain: str = ""


@dataclass
class SelectionContext:
    now: dt.datetime
    active_domains: Sequence[str]
    targets: Mapping[str, int]  # domaine -> niveau de travail
    states: Mapping[str, ReviewState] = field(default_factory=dict)
    domain_mastery: Mapping[str, float] = field(default_factory=dict)
    recent_accuracy: Mapping[tuple[str, int], float] = field(default_factory=dict)
    exclude: set[str] = field(default_factory=set)  # répondues aujourd'hui, réservées…
    fixed_level: int | None = None


STRETCH_ACCURACY = 0.8
CONSOLIDATE_ACCURACY = 0.4


def effective_level(ctx: SelectionContext, domain: str, rng: random.Random) -> int:
    if ctx.fixed_level is not None:
        return ctx.fixed_level
    target = ctx.targets.get(domain, 1)
    acc = ctx.recent_accuracy.get((domain, target))
    if acc is not None and acc < CONSOLIDATE_ACCURACY and target > 1:
        return target - 1
    if acc is not None and acc >= STRETCH_ACCURACY and target < 6 and rng.random() < 0.3:
        return target + 1
    return target


def select_questions(candidates: Iterable[Candidate], ctx: SelectionContext, n: int,
                     rng: random.Random | None = None) -> list[str]:
    rng = rng or random.Random()
    if n <= 0:
        return []
    pool = [c for c in candidates if c.domain in ctx.active_domains and c.id not in ctx.exclude]
    by_id = {c.id: c for c in pool}

    # 1. Révisions dues
    due = []
    for cid, st in ctx.states.items():
        if cid in by_id and st.due is not None and st.due <= ctx.now:
            overdue = (ctx.now - st.due).total_seconds()
            due.append((-overdue, st.ef, cid))
    due.sort()
    unseen = [c for c in pool if c.id not in ctx.states]
    review_slots = n if not unseen else max(0, n - 1)
    chosen: list[str] = []
    used_domains: list[str] = []
    for _, _, cid in due:
        if len(chosen) >= review_slots:
            break
        chosen.append(cid)
        used_domains.append(by_id[cid].domain)

    # 2. Nouvelles questions, domaines faibles d'abord, sans doublon de domaine
    domains = [d for d in ctx.active_domains if any(c.domain == d for c in unseen)]
    rng.shuffle(domains)  # départage aléatoire à maîtrise égale
    domains.sort(key=lambda d: (d in used_domains, ctx.domain_mastery.get(d, 0.0)))
    for domain in domains:
        if len(chosen) >= n:
            break
        lvl = effective_level(ctx, domain, rng)
        options = [c for c in unseen if c.domain == domain and c.id not in chosen]
        if not options:
            continue
        # Le niveau visé d'abord, puis les niveaux les plus proches (inférieurs prioritaires).
        options.sort(key=lambda c: (abs(c.level - lvl), c.level > lvl))
        best = abs(options[0].level - lvl), options[0].level > lvl
        same = [c for c in options if (abs(c.level - lvl), c.level > lvl) == best]
        # Tirage d'abord du sous-domaine puis de la question : couvre tout le programme
        # et évite qu'un sous-domaine très fourni (exercices calculés) ne domine.
        subdomains = sorted({c.subdomain for c in same})
        sub = rng.choice(subdomains)
        pick = rng.choice([c for c in same if c.subdomain == sub])
        chosen.append(pick.id)
        used_domains.append(domain)

    # 3. Compléments : autres nouveautés puis révisions non encore échues les plus anciennes
    if len(chosen) < n:
        rest = [c for c in unseen if c.id not in chosen]
        rng.shuffle(rest)
        for c in rest:
            if len(chosen) >= n:
                break
            chosen.append(c.id)
    if len(chosen) < n:
        later = sorted((st.due or ctx.now, cid) for cid, st in ctx.states.items()
                       if cid in by_id and cid not in chosen)
        for _, cid in later:
            if len(chosen) >= n:
                break
            chosen.append(cid)
    return chosen[:n]
