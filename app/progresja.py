from __future__ import annotations

PROG_POWTORZEN = 10
PODBICIE_KG = 2.5
WYSILEK_MAKS = 5

def bez_progresji(p: dict) -> bool:
    return "bez progresji" in (p.get("progression_note") or "").lower()

def ciezar_na_dzis(p: dict, o: dict | None) -> dict | None:

    if p.get("measure") == "time":
        return None
    plan = float(p["weight_planned_kg"]) if p.get("weight_planned_kg") else None
    ostatni = float(o["max_kg"]) if o and o.get("max_kg") else None
    if bez_progresji(p) or ostatni is None:
        kg = plan if plan is not None else ostatni
        if kg is None:
            return None
        return {"kg": kg, "podbicie": False, "z": ostatni, "zrodlo": "plan" if plan is not None else "ostatnio"}
    baza = (
        o["min_kg"] == o["max_kg"]
        and (o.get("serie") or 0) >= 2
        and (o.get("min_powt") or 0) >= PROG_POWTORZEN
    )
    if o.get("oceny_nowe"):
        ledwo = (o.get("ost_rir") == 0 or bool(o.get("ost_upadek"))) and (o.get("ost_powt") or 0) <= PROG_POWTORZEN
        idzie = baza and not ledwo
    else:
        idzie = baza and (o.get("wysilek") or 0) < WYSILEK_MAKS
    return {"kg": ostatni + PODBICIE_KG if idzie else ostatni, "podbicie": idzie, "z": ostatni, "zrodlo": "ostatnio"}

def powtorzenia_na_dzis(p: dict, o: dict | None) -> dict | None:

    if "+1 powtórzenie" not in (p.get("progression_note") or "").lower() or not o:
        return None
    poprzednie = o.get("powt") or []
    if not poprzednie:
        return None
    gora_planu = p.get("reps_max")
    cel = [min(n + 1, gora_planu) if gora_planu is not None else n + 1 for n in poprzednie]
    return {"cel": cel, "z": poprzednie, "gora": gora_planu is not None and all(n >= gora_planu for n in cel)}
