from __future__ import annotations

import os
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

import db
import postep
import progresja

BASE = Path(__file__).parent

UKLAD = None

LIMIT_SERII = 3

_ZAPISANE_SERIE: dict[str, None] = {}
_ZAPISANE_SERIE_LIMIT = 500

app = FastAPI(title="Health Dashboard — trening")
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
templates = Jinja2Templates(directory=BASE / "templates")

@app.middleware("http")
async def blokada_zapisu_w_podgladzie(request: Request, call_next):

    if os.environ.get("HEALTH_PREVIEW_READONLY") == "1" and request.method not in ("GET", "HEAD"):
        return PlainTextResponse("Podgląd testowy jest tylko do odczytu.", status_code=403)
    return await call_next(request)

def kg(wartosc) -> str:

    if wartosc is None:
        return ""
    return f"{float(wartosc):g}".replace(".", ",")

def zakres_tygodnia(data) -> str:

    if data is None:
        return ""
    poniedzialek = data - timedelta(days=data.weekday())
    niedziela = poniedzialek + timedelta(days=6)
    if poniedzialek.month == niedziela.month:
        return f"{poniedzialek.day}–{niedziela.strftime('%d.%m.%Y')}"
    return f"{poniedzialek.strftime('%d.%m')}–{niedziela.strftime('%d.%m.%Y')}"

MIEJSCA = {"dom": "dom", "trasa": "trasa", "silownia": "siłownia"}

def miejsce(kod) -> str:

    return MIEJSCA.get(kod, kod or "")

templates.env.filters["kg"] = kg
templates.env.filters["tydzien"] = zakres_tygodnia
templates.env.filters["miejsce"] = miejsce
templates.env.filters["nazwa_metryki"] = lambda k: postep.SKROTY.get(k, k)
templates.env.globals["uklad"] = UKLAD

def _liczba(wartosc: str | None) -> float | None:

    if wartosc is None or str(wartosc).strip() == "":
        return None
    return float(str(wartosc).strip().replace(",", "."))

def _rozbij_ciezar(lacznie: float | None, gryf: float) -> tuple[float, float]:

    if lacznie is None:
        return gryf, 0.0
    if lacznie < gryf:
        return 0.0, lacznie
    return gryf, lacznie - gryf

def _przerwa(wartosc: str | None) -> int | None:

    liczba = _liczba(wartosc)
    if liczba is None or liczba < 0:
        return None
    return int(liczba)

def _zapas(wartosc: str | None, upadek: str | None) -> int | None:

    if wartosc is not None and str(wartosc).strip():
        try:
            liczba = int(str(wartosc).strip())
        except ValueError:
            return None
        return liczba if 0 <= liczba <= 3 else None
    return 0 if upadek else None

def _upadek(wartosc: str | None, rir: str | None) -> bool | None:

    zaznaczony = str(wartosc or "").strip().lower() in {"on", "1", "true"}
    if zaznaczony:
        return True
    return False if _zapas(rir, None) is not None else None

def _wysilek(wartosc: str | None) -> int | None:

    if wartosc is None or str(wartosc).strip() == "":
        return None
    try:
        liczba = int(str(wartosc).strip())
    except ValueError:
        return None
    return liczba if 1 <= liczba <= 5 else None

def _zamknieta(performed_id: int) -> bool:

    naglowek = db.session_header(performed_id)
    return naglowek is None or naglowek["closed_at"] is not None

@app.get("/zdrowie")
def zdrowie():

    with db.cursor() as cur:
        cur.execute("select 1 as ok")
        cur.fetchone()
    return {"status": "ok"}

DNI = ("pon", "wt", "śr", "czw", "pt", "sob", "nd")

def poniedzialek(dzien: date) -> date:
    return dzien - timedelta(days=dzien.weekday())

def zakres_krotki(pon: date) -> str:

    nd = pon + timedelta(days=6)
    if pon.month == nd.month:
        tekst = f"{pon.day}–{nd.day}.{nd.month:02d}"
    else:
        tekst = f"{pon.day}.{pon.month:02d}–{nd.day}.{nd.month:02d}"
    if nd.year != date.today().year:
        tekst += f".{nd.year}"
    return tekst

MIESIACE = ("styczeń", "luty", "marzec", "kwiecień", "maj", "czerwiec", "lipiec",
            "sierpień", "wrzesień", "październik", "listopad", "grudzień")

def mini_kalendarz(pon: date) -> dict:

    czwartek = pon + timedelta(days=3)
    pierwszy = czwartek.replace(day=1)
    dzis = date.today()
    tygodnie = []
    start = poniedzialek(pierwszy)
    while start.month == pierwszy.month or start < pierwszy:
        dni = [start + timedelta(days=i) for i in range(7)]
        tygodnie.append({
            "pon": start.isoformat(),
            "wybrany": start == pon,
            "dni": [{"dzien": d.day, "w_miesiacu": d.month == pierwszy.month, "dzis": d == dzis} for d in dni],
        })
        start += timedelta(days=7)
    return {"miesiac": f"{MIESIACE[pierwszy.month - 1]} {pierwszy.year}", "tygodnie": tygodnie}

def ciezary_na_dzis(pozycje: list[dict]) -> dict[int, dict]:

    ostatnio = db.last_session_sets([p["exercise_id"] for p in pozycje])
    wynik = {}
    for p in pozycje:
        cel = progresja.ciezar_na_dzis(p, ostatnio.get(p["exercise_id"]))
        if cel:
            wynik[p["id"]] = cel
    return wynik

def do_podbicia(pozycje: list[dict], cele: dict[int, dict] | None = None) -> list[dict]:

    cele = cele if cele is not None else ciezary_na_dzis(pozycje)
    return [{"exercise": p["exercise"], "z": cele[p["id"]]["z"], "na": cele[p["id"]]["kg"]}
            for p in pozycje if p["id"] in cele and cele[p["id"]]["podbicie"]]

def opis_tygodnia(pon: date, biezacy: date) -> str:
    roznica = (pon - biezacy).days // 7
    if roznica == 0:
        return "ten tydzień"
    if roznica == 1:
        return "następny tydzień"
    if roznica == -1:
        return "poprzedni tydzień"
    return f"za {roznica} tyg." if roznica > 0 else f"{-roznica} tyg. temu"

def rozloz_kolejke(kolejka: list[dict], biezacy: date, biezacy_zajety: bool) -> dict[date, dict]:

    rozklad: dict[date, dict] = {}
    if not kolejka:
        return rozklad
    termin = biezacy + timedelta(days=7 if biezacy_zajety else 0)
    if not kolejka[0]["plan_ruszyl"]:
        termin = max(termin, poniedzialek(kolejka[0]["planned_on"]))
    for pozycja in kolejka:
        rozklad[termin] = pozycja
        termin += timedelta(days=7)
    return rozklad

templates.env.globals["dni"] = DNI

@app.get("/")
def tydzien(request: Request, tydzien: str | None = None, dodaj: int = 0):
    trwa = db.open_session()


    if trwa and tydzien is None:
        return RedirectResponse(f"/sesja/{trwa['performed_id']}", status_code=303)

    biezacy = poniedzialek(date.today())
    try:
        wybrany = poniedzialek(date.fromisoformat(tydzien)) if tydzien else biezacy
    except ValueError:
        wybrany = biezacy

    kolejka = db.plan_queue()
    wykonane = db.sessions_in_week(wybrany)
    w_biezacym = wykonane if wybrany == biezacy else db.sessions_in_week(biezacy)

    if not kolejka and not wykonane and wybrany == biezacy:
        return templates.TemplateResponse(
            request, "brak-planu.html", {"tytul": "Brak planu"}
        )

    sesja = rozloz_kolejke(kolejka, biezacy, bool(w_biezacym)).get(wybrany)


    mozna_dodac = wybrany == biezacy and bool(wykonane) and bool(kolejka) and not trwa
    dodany = bool(dodaj) and mozna_dodac
    if dodany:
        sesja = kolejka[0]

    pozycje = db.plan_items(sesja["planned_id"]) if sesja else []



    nastepny_w_kolejce = bool(sesja and kolejka and sesja["planned_id"] == kolejka[0]["planned_id"])
    mozna_startowac = sesja is not None and not trwa and (
        wybrany == biezacy or (wybrany > biezacy and nastepny_w_kolejce)
    )
    wczesniej = mozna_startowac and wybrany != biezacy


    cele = ciezary_na_dzis(pozycje) if mozna_startowac else {}
    zakres = zakres_krotki(wybrany)


    if sesja:
        tytul_tygodnia = sesja["label"]
    elif wykonane:
        tytul_tygodnia = wykonane[-1]["label"]
    else:
        tytul_tygodnia = "Bez treningu"
    return templates.TemplateResponse(
        request,
        "tydzien.html",
        {
            "tytul": zakres,
            "tytul_paska": f"Tydzień {zakres}",
            "zakladka": "trening",
            "zakres": zakres,
            "tytul_tygodnia": tytul_tygodnia,
            "kalendarz": mini_kalendarz(wybrany),
            "opis": opis_tygodnia(wybrany, biezacy),
            "poprzedni": (wybrany - timedelta(days=7)).isoformat(),
            "nastepny": (wybrany + timedelta(days=7)).isoformat(),
            "wybrany": wybrany.isoformat(),
            "biezacy": wybrany == biezacy,
            "wykonane": wykonane,
            "sesja": sesja,
            "mozna_startowac": mozna_startowac,


            "podbicie": do_podbicia(pozycje, cele) if mozna_startowac else None,
            "cele": cele,
            "mozna_dodac": mozna_dodac and not dodany,
            "dodany": dodany,
            "wczesniej": wczesniej,
            "zakres_biezacy": zakres_krotki(biezacy),
            "poprzedni_w_kolejce": None if (mozna_startowac or not kolejka or wybrany < biezacy) else kolejka[0]["label"],
            "pozycje": pozycje,
            "limit_serii": LIMIT_SERII,
            "ostatnie": db.last_results(),
        },
    )

@app.post("/plan/rozdziel-serie")
def rozdziel_serie(group: str = Form(...)):

    grupa = group.strip()
    if grupa:
        db.split_superset_group(grupa)
    return RedirectResponse("/", status_code=303)

@app.post("/sesja/start")
def start(planned_id: int = Form(...), location: str = Form("dom")):
    nowa = db.start_session(planned_id, location)
    return RedirectResponse(f"/sesja/{nowa}", status_code=303)

@app.get("/sesja/start")
def start_get():

    return RedirectResponse("/", status_code=303)

@app.get("/sesja/{performed_id}")
def sesja(request: Request, performed_id: int):
    naglowek = db.session_header(performed_id)
    if naglowek is None:
        return RedirectResponse("/", status_code=303)
    if naglowek["closed_at"]:
        return RedirectResponse(f"/sesja/{performed_id}/podsumowanie", status_code=303)

    pozycje = db.plan_items(naglowek["planned_id"], performed_id) if naglowek["planned_id"] else []
    zrobione = db.sets_of(performed_id)
    historia = db.last_session_sets([p["exercise_id"] for p in pozycje])
    cele_powtorzen = {
        p["id"]: cel for p in pozycje
        if (cel := progresja.powtorzenia_na_dzis(p, historia.get(p["exercise_id"])))
    }

    wg_pozycji: dict[int | None, list[dict]] = {}
    for s in zrobione:
        wg_pozycji.setdefault(s["planned_item_id"], []).append(s)

    return templates.TemplateResponse(
        request,
        "sesja.html",
        {
            "tytul": naglowek["label"] or "Trening",
            "zakladka": "trening",
            "naglowek": naglowek,
            "pozycje": pozycje,
            "serie": wg_pozycji,
            "poza_planem": wg_pozycji.get(None, []),
            "ostatnie": db.last_results(),
            "katalog": db.exercises(),
            "odczucia": db.item_feedback(performed_id),
            "limit_serii": LIMIT_SERII,
            "cele": ciezary_na_dzis(pozycje),
            "gumy": db.last_gums(),
            "cele_powtorzen": cele_powtorzen,
        },
    )

@app.post("/sesja/{performed_id}/robie-teraz")
def robie_teraz(performed_id: int, planned_item_id: int = Form(...)):

    if _zamknieta(performed_id):
        return RedirectResponse(f"/sesja/{performed_id}/podsumowanie", status_code=303)
    db.do_now(performed_id, planned_item_id)
    return RedirectResponse(f"/sesja/{performed_id}#poz-{planned_item_id}", status_code=303)

@app.post("/sesja/{performed_id}/rozdziel-serie")
def rozdziel_serie_w_sesji(performed_id: int, group: str = Form(...)):

    if _zamknieta(performed_id):
        return RedirectResponse(f"/sesja/{performed_id}/podsumowanie", status_code=303)

    grupa = group.strip()
    if grupa:
        naglowek = db.session_header(performed_id)
        if naglowek and naglowek["planned_id"]:
            db.clear_superset_group_for_session(naglowek["planned_id"], grupa)
        db.split_superset_group(grupa)
    return RedirectResponse(f"/sesja/{performed_id}", status_code=303)

@app.post("/sesja/{performed_id}/podmiana")
def podmiana(performed_id: int, planned_item_id: int = Form(...), zamiennik_id: str = Form(""),
             zamiennik: str = Form(""), note: str = Form("")):

    if _zamknieta(performed_id):
        return RedirectResponse(f"/sesja/{performed_id}/podsumowanie", status_code=303)
    z_planu = db.planned_exercise_id(planned_item_id)
    if zamiennik_id.strip().isdigit() and db.exercise(int(zamiennik_id)):
        wybrane = int(zamiennik_id)
    elif zamiennik.strip():
        wybrane = db.find_or_create_exercise(zamiennik)
    else:
        wybrane = z_planu
    if z_planu is None:
        return RedirectResponse(f"/sesja/{performed_id}", status_code=303)
    if wybrane == z_planu:
        db.clear_substitution(performed_id, planned_item_id)
    else:
        db.set_substitution(performed_id, planned_item_id, wybrane, note.strip() or None)
    return RedirectResponse(f"/sesja/{performed_id}#poz-{planned_item_id}", status_code=303)

@app.post("/sesja/{performed_id}/podmiana/cofnij")
def cofnij_podmiane(performed_id: int, planned_item_id: int = Form(...)):
    if _zamknieta(performed_id):
        return RedirectResponse(f"/sesja/{performed_id}/podsumowanie", status_code=303)
    db.clear_substitution(performed_id, planned_item_id)
    return RedirectResponse(f"/sesja/{performed_id}#poz-{planned_item_id}", status_code=303)

@app.post("/sesja/{performed_id}/seria")
def dodaj_serie(
    performed_id: int,
    planned_item_id: str = Form(""),
    exercise_id: int = Form(...),
    zamiennik: str = Form(""),
    repetitions: str = Form(""),
    duration_seconds: str = Form(""),
    bar_weight_kg: str = Form("0"),
    weight_total_kg: str = Form(""),
    note: str = Form(""),
    guma: str = Form(""),
    rest_seconds: str = Form(""),
    rir: str = Form(""),
    upadek: str = Form(""),
    zapis_id: str = Form(""),
):
    if _zamknieta(performed_id):
        return RedirectResponse(f"/sesja/{performed_id}/podsumowanie", status_code=303)

    zapis_id = zapis_id.strip()[:64]
    if zapis_id and zapis_id in _ZAPISANE_SERIE:
        return RedirectResponse(f"/sesja/{performed_id}", status_code=303)

    podmienione_z = None
    docelowe = exercise_id
    gryf_katalogowy = _liczba(bar_weight_kg) or 0

    if zamiennik.strip():

        podmienione_z = exercise_id
        docelowe = db.find_or_create_exercise(zamiennik)
        if docelowe == podmienione_z:
            podmienione_z = None
        else:



            gryf_katalogowy = db.bar_weight(docelowe)

    pozycja = int(planned_item_id) if planned_item_id.strip() else None

    if podmienione_z is None and pozycja is not None:


        wybrany = db.substitution(performed_id, pozycja)
        if wybrany and wybrany["exercise_id"] == docelowe:
            z_planu = db.planned_exercise_id(pozycja)
            if z_planu != docelowe:
                podmienione_z = z_planu

    juz = [s for s in db.sets_of(performed_id) if s["planned_item_id"] == pozycja]
    if pozycja is not None and len(juz) >= LIMIT_SERII:
        return RedirectResponse(f"/sesja/{performed_id}#poz-{pozycja}", status_code=303)

    numer = max((s["set_number"] for s in juz), default=0) + 1

    gryf, talerze = _rozbij_ciezar(_liczba(weight_total_kg), gryf_katalogowy)

    db.add_set(
        performed_session_id=performed_id,
        planned_item_id=pozycja,
        exercise_id=docelowe,
        set_number=numer,
        repetitions=int(_liczba(repetitions)) if _liczba(repetitions) else None,
        duration_seconds=int(_liczba(duration_seconds)) if _liczba(duration_seconds) else None,
        bar_weight_kg=gryf,
        added_weight_kg=talerze,
        substituted_from_exercise_id=podmienione_z,
        note=guma.strip()[:80] or note.strip() or None,

        rest_seconds=_przerwa(rest_seconds) if numer > 1 else None,
        reps_in_reserve=_zapas(rir, upadek.strip().lower() in {"on", "1", "true"}),
        to_failure=_upadek(upadek, rir),
    )
    if zapis_id:
        _ZAPISANE_SERIE[zapis_id] = None
        if len(_ZAPISANE_SERIE) > _ZAPISANE_SERIE_LIMIT:
            del _ZAPISANE_SERIE[next(iter(_ZAPISANE_SERIE))]
    return RedirectResponse(f"/sesja/{performed_id}#poz-{pozycja or 'extra'}", status_code=303)

@app.post("/sesja/{performed_id}/seria/{set_id}/popraw")
def popraw_serie(
    performed_id: int,
    set_id: int,
    planned_item_id: str = Form(""),
    repetitions: str = Form(""),
    duration_seconds: str = Form(""),
    bar_weight_kg: str = Form("0"),
    weight_total_kg: str = Form(""),
    guma: str = Form(""),
    rest_seconds: str = Form(""),
    rir: str = Form(""),
    upadek: str = Form(""),
):
    if _zamknieta(performed_id):
        return RedirectResponse(f"/sesja/{performed_id}/podsumowanie", status_code=303)

    gryf, talerze = _rozbij_ciezar(_liczba(weight_total_kg), _liczba(bar_weight_kg) or 0)

    db.update_set(
        set_id,
        repetitions=int(_liczba(repetitions)) if _liczba(repetitions) else None,
        duration_seconds=int(_liczba(duration_seconds)) if _liczba(duration_seconds) else None,
        bar_weight_kg=gryf,
        added_weight_kg=talerze,
        rest_seconds=_przerwa(rest_seconds),
        reps_in_reserve=_zapas(rir, upadek.strip().lower() in {"on", "1", "true"}),
        to_failure=_upadek(upadek, rir),
        note=guma.strip()[:80] or None,
    )
    kotwica = planned_item_id.strip() or "extra"
    return RedirectResponse(f"/sesja/{performed_id}#poz-{kotwica}", status_code=303)

@app.post("/sesja/{performed_id}/seria/{set_id}/skasuj")
def skasuj_serie(performed_id: int, set_id: int, planned_item_id: str = Form("")):
    if _zamknieta(performed_id):
        return RedirectResponse(f"/sesja/{performed_id}/podsumowanie", status_code=303)

    db.delete_set(set_id)
    kotwica = planned_item_id.strip() or "extra"
    return RedirectResponse(f"/sesja/{performed_id}#poz-{kotwica}", status_code=303)

@app.post("/sesja/{performed_id}/odczucie")
def odczucie(
    performed_id: int,
    exercise_id: int = Form(...),
    planned_item_id: str = Form(""),
    pain_note: str = Form(""),
    effort: str = Form(""),
    boli: str = Form(""),
    note: str = Form(""),
):

    if _zamknieta(performed_id):
        return RedirectResponse(f"/sesja/{performed_id}/podsumowanie", status_code=303)




    if effort.strip() and _wysilek(effort) is None:
        return RedirectResponse(f"/sesja/{performed_id}", status_code=303)




    opis = "" if boli == "nie" else pain_note.strip()

    db.save_item_feedback(
        performed_session_id=performed_id,
        planned_item_id=int(planned_item_id) if planned_item_id.strip() else None,
        exercise_id=exercise_id,
        pain_note=opis or None,
        effort=_wysilek(effort),
        note=note.strip() or None,
    )
    kotwica = planned_item_id.strip() or "extra"
    return RedirectResponse(f"/sesja/{performed_id}#poz-{kotwica}", status_code=303)

@app.post("/sesja/{performed_id}/zamknij")
def zamknij(performed_id: int, feeling: str = Form(""), notes: str = Form("")):
    db.close_session(performed_id, feeling, notes)
    return RedirectResponse(f"/sesja/{performed_id}/podsumowanie", status_code=303)

@app.get("/sesja/{performed_id}/podsumowanie")
def podsumowanie(request: Request, performed_id: int):
    naglowek = db.session_header(performed_id)
    if naglowek is None:
        return RedirectResponse("/", status_code=303)
    return templates.TemplateResponse(
        request,
        "podsumowanie.html",
        {
            "tytul": "Podsumowanie",
            "zakladka": "historia",
            "naglowek": naglowek,
            "odchylenia": db.deviations(performed_id) if naglowek["planned_id"] else [],
            "serie": db.sets_of(performed_id),
            "odczucia": db.session_feedback(performed_id),
        },
    )

@app.get("/historia")
def historia(request: Request):

    return templates.TemplateResponse(
        request,
        "historia.html",
        {"tytul": "Historia", "sesje": db.closed_sessions(), "zakladka": "historia"},
    )

@app.get("/postep")
def postep_lista(request: Request):
    return templates.TemplateResponse(
        request,
        "postep.html",
        {"tytul": "Postęp", "cwiczenia": db.exercises_with_history(), "zakladka": "postep"},
    )

@app.get("/postep/{exercise_id}")
def postep_cwiczenia(
    request: Request, exercise_id: int, metryka: str = "", widok: str = ""
):
    cwiczenie = db.exercise(exercise_id)
    if cwiczenie is None:
        return RedirectResponse("/postep", status_code=303)

    ostatni = db.closed_session_count()
    historia_ = db.exercise_history(exercise_id)
    dostepne = postep.dostepne_metryki(cwiczenie, historia_)
    wybrana = metryka if metryka in dostepne else postep.domyslna_metryka(cwiczenie, historia_)
    punkty = postep.punkty(historia_, wybrana)
    start = punkty[0].wartosc if punkty else None
    teraz = punkty[-1].wartosc if punkty else None
    jednostka = "kg" if wybrana in ("1rm", "ciezar", "tonaz") else ("s" if wybrana == "czas" else "powt.")
    od_pomiaru = widok == "pomiar"
    pierwszy = punkty[0].nr if od_pomiaru and punkty else 1

    return templates.TemplateResponse(
        request,
        "postep-cwiczenie.html",
        {
            "tytul": cwiczenie["name"],
            "tytul_paska": "",
            "wstecz_href": "/postep",
            "wstecz_tekst": "‹ Postęp",
            "cwiczenie": cwiczenie,
            "cwiczenia": db.exercises_with_history(),
            "historia": list(reversed(historia_)),
            "metryka": wybrana,
            "metryki": dostepne,
            "opis_metryki": postep.METRYKI[wybrana],
            "punkty": punkty,
            "svg": postep.wykres(
                punkty,
                pierwszy,
                ostatni,
                jednostka,
            ),
            "niepewne": [p for p in punkty if not p.pewny],
            "start": start,
            "teraz": teraz,
            "roznica": teraz - start if teraz is not None and start is not None else None,
            "jednostka": jednostka,
            "od_pomiaru": od_pomiaru,
            "widok_query": "?widok=pomiar" if od_pomiaru else "",
            "ostatni_trening": ostatni,
            "zakladka": "postep",
        },
    )
