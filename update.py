"""Holt passende IT-Stellen aus der Jobsuche der Arbeitsagentur und schreibt stellen.js. Nur Python-Standardbibliothek."""
import datetime as dt, json, re, sys, time, urllib.error, urllib.parse, urllib.request

BASE = "https://www.arbeitsagentur.de/jobsuche/"
QUERIES = ["Scrum Master", "Agile Coach", "Product Owner", "KI Manager", "Künstliche Intelligenz Einführung", "Change Management IT",
           "Prozessmanager Digitalisierung", "IT-Projektleiter", "Requirements Engineer", "Business Analyst IT", "Intralogistik Software",
           "Service Delivery Manager", "Teamleiter Softwareentwicklung"]
# Titel mit diesen Wörtern werden übersprungen
SKIP = re.compile(r"trainee|\bbim\b|bim-|automatisierungstechnik|verwaltungsdirekt|executive|softwareentwickler|finance transformation|werkstud|praktik|ausbild|dual|junior|student|minijob|aushilf|administrator|techniker|\btga\b|\bbau|hochbau|tiefbau|immobil|elektro|telekommunikationsanlagen|vertrieb|sales|marketing|recruit|talent|personalref|steuer|\btax\b|audit|valuation|controlling|pricing|salesforce|successfactors|\bdirector\b|head of|geschäftsführ|vorstand|jurist|legal|architekt|devops|\bdba\b|network|netzwerk|test engineer|commissioning|grid|beamline|kommunikation manager|corporate resp|human relations|business development|alliance|\bpr\b", re.I)
# Reihenfolge entscheidet: Der erste Treffer im Titel bestimmt den Bereich
CATS = [("scrum", r"scrum|agile? coach|agiler? (team ?)?coach|agile master|release train|agile transformation"),
        ("ki", r"\bki\b|\bki-|\bai\b|\bai-|künstliche intelligenz|genai|automatisierung"),
        ("change", r"\bchange\b|transformation|veränderung|prozess-?manag|prozessoptim|process excellence|process manag|organisationsentwicklung|it-? ?business partner"),
        ("po", r"product owner|produktverantwort|requirements|anforderung|business.?analyst"),
        ("pl", r"(it|digitali\w*|software|technische\w*)\W.*(projekt|project)|(projekt|project).*\b(it|digitali\w*|software)\b|it-projekt"),
        ("soft", r"intralogistik|logistiksoftware|lagerprozess|warehouse|\bwms\b|service delivery|(teamleit|team ?lead|leit)\w*.*(software|entwickl)")]
# Begriffe aus dem Profil, die in der Beschreibung für eine Stelle sprechen
PLUS = [("Scrum", r"\bscrum\b"), ("SAFe", r"\bSAFe\b"), ("Kanban", r"\bkanban\b"), ("Coaching", r"coach"), ("Moderation", r"moderat|workshop"),
        ("KI", r"\bki\b|\bki-|künstliche\w* intelligenz|\bllm|generative"), ("Veränderungsmanagement", r"change.?management|veränderungs(manag|proz)"),
        ("Prozessverbesserung", r"prozess(optim|verbess|manag)|optimier\w* \w*prozess"), ("Softwareentwicklung", r"softwareentwickl|entwicklungsteam|\bci/cd\b"),
        ("Anforderungsanalyse", r"anforderungs(analyse|manag)|requirements"), ("Lagerlogistik", r"intralogistik|lager(verwaltung|prozess|automat)|warehouse")]
# Spezialwissen oder Erfahrung, die erst zu klären ist
CHECK = re.compile(r"\bsap\b|karten|payment|wertpapier|kredit|geldanlage|versicherungsmathem|\blinux\b|cyber|security|governance|itil.{0,30}zertifi|strategieberatung|managementberatung|erfahrung als product owner|disziplinarisch|budgetverantwort", re.I)
EXTERN = "Nur Kurzanzeige: Aufgaben und Anforderungen stehen auf der verlinkten Seite."
MONTHS = {m: i + 1 for i, m in enumerate("januar februar märz april mai juni juli august september oktober november dezember".split())}


class Gone(Exception):
    pass


def state(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (privater Stellenmonitor, 1x taeglich)", "Accept-Language": "de"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                page = r.read().decode("utf-8", "replace")
            break
        except urllib.error.HTTPError as e:
            if e.code in (404, 410):
                raise Gone(url)
            if attempt == 2:
                raise
        except OSError:
            if attempt == 2:
                raise
        time.sleep(5 * (attempt + 1))
    m = re.search(r'<script[^>]*id="ng-state"[^>]*>(.*?)</script>', page, re.S)
    if not m:
        raise RuntimeError("Seite ohne Daten: " + url)
    return json.loads(m.group(1))


def clean(title):
    title = re.sub(r"\s*[(\[]\s*[mwdfx]\s*[/|,*]\s*[mwdfx](\s*[/|,*]\s*[mwdfxo])*\s*[)\]]", "", title or "", flags=re.I)
    return re.sub(r"\s+", " ", title).strip(" -–|")[:110]


def category(title):
    return next((c for c, rx in CATS if re.search(rx, title, re.I)), "")


def deadline(text, published):
    for m in re.finditer(r"(\d{1,2})\. ?(\d{1,2}|[A-Za-zä]{3,9})\.? ?(20\d\d)?", text):
        before = text[max(0, m.start() - 70):m.start()].lower()
        if not re.search(r"frist|bewerbungsschluss|bewerb[^.]*\bbis\b|bis (zum|spätestens)[^.]*$", before) or re.search(r"\b(ab|befristet[^.]*)( dem| zum)? ?$", before):
            continue
        mon = int(m[2]) if m[2].isdigit() else MONTHS.get(m[2].lower())
        try:
            start = dt.date.fromisoformat(published)
            d = dt.date(int(m[3] or start.year), mon, int(m[1]))
            if d < start:  # Jahr fehlt oder ist vertippt
                d = d.replace(year=d.year + 1)
        except (TypeError, ValueError):
            continue
        if start <= d <= start + dt.timedelta(days=200):
            return d.isoformat()
    return ""


def homeoffice(d, text):
    for k, v in d.items():
        if "homeoffice" in k.lower() and (v is True or isinstance(v, str) and v and not re.search(r"kein|nicht|nein", v, re.I)):
            return True
    return bool(re.search(r"home.?office|mobile[sn]? arbeiten|\bremote\b|hybrid", text, re.I))


def convert(ref, d, km, today):
    text = re.sub(r"[\s*#•\\]+", " ", d.get("stellenangebotsBeschreibung") or "").strip()
    raw = d.get("stellenangebotsTitel") or d.get("hauptberuf") or ""
    title, full = clean(raw), raw + " " + text
    loc = (d.get("stellenlokationen") or [{}])[0]
    published = (d.get("datumErsteVeroeffentlichung") or today)[:10]
    lo, hi = d.get("gehaltsspanneVon") or d.get("festgehalt"), d.get("gehaltsspanneBis") or d.get("festgehalt")
    mul = 1 if d.get("verguetungsangabe") == "JAHRESGEHALT" else 12
    try:
        lo, hi = round(float(lo) * mul), round(float(hi) * mul)
    except (TypeError, ValueError):
        lo = hi = None
    if lo and not 25000 <= lo <= 200000:
        lo = hi = None
    short = len(text) < 700
    quali = ""
    if re.search(r"studium|hochschulabschluss|studienabschluss|bachelor|master\b(?<!scrum master)", text, re.I):
        quali = "offen" if re.search(r"vergleichbar|gleichwertig|ausbildung|quereinst|alternativ", text, re.I) else "studium"
    hits = [n for n, rx in PLUS if re.search(rx, full, 0 if n == "SAFe" else re.I)]
    cat = category(title)
    if quali == "studium" or CHECK.search(title) or len(hits) < 2 and not short or cat != "soft" and CHECK.search(text) and len(hits) < 4:
        fit = "C"
    elif short or len(hits) < (4 if cat in ("scrum", "ki", "change", "soft") else 5):
        fit = "B"
    else:
        fit = "A"
    if short:
        hint = EXTERN
    else:
        hint = ("Genannt: " + ", ".join(hits[:4]) + ". " if hits else "") + "Automatisch eingestuft, Anforderungen in der Anzeige prüfen."
    tariff = next((n for n, rx in [("BAT-KF", r"BAT-KF"), ("AVR", r"\bAVR\b"), ("TVöD", r"TVöD"), ("TV-L", r"\bTV-L\b"), ("Haustarif", r"Haustarif")] if re.search(rx, text, re.I)), "")
    group = re.search(r"\b(?:EG|E|Entgeltgruppe) ?(9 ?[abc]|1[0-5])\b", text) if tariff else None
    return dict(cat=cat, fit=fit, title=title, employer=re.sub(r"\s+", " ", d.get("firma") or "")[:70],
                city=((loc.get("adresse") or {}).get("ort") or "").split(",")[0], km=km, lat=round(loc.get("breite") or 0, 2), lng=round(loc.get("laenge") or 0, 2),
                published=published, salMin=lo, salMax=hi, home=homeoffice(d, text), full=bool(d.get("arbeitszeitVollzeit")),
                part=any(d.get("arbeitszeitTeilzeit" + x) for x in ("Vormittag", "Nachmittag", "Abend", "Flexibel")),
                lead=bool(re.search(r"teamleit|team ?lead|abteilungsleit", raw, re.I)), quali=quali,
                contract={"UNBEFRISTET": "unbefristet", "BEFRISTET": "befristet"}.get(d.get("vertragsdauer"), ""),
                deadline=deadline(text, published), group="EG " + group[1] if group else "", tariff=tariff, hint=hint,
                url=BASE + "jobdetail/" + urllib.parse.quote(ref), source="Arbeitsagentur", firstSeen=today, lastSeen=today, active=True)


def main():
    today = dt.date.today().isoformat()
    with open("stellen.js", encoding="utf-8") as f:
        data = json.loads(f.read().split("=", 1)[1].strip().rstrip(";"))
    jobs = data["items"]
    found, ok = {}, 0
    for q in QUERIES:
        for page in (1, 2):
            try:
                res = state(BASE + "suche?" + urllib.parse.urlencode(dict(angebotsart=1, was=q, wo="Dortmund", umkreis=100, zeitarbeit="false", veroeffentlichtseit=14, page=page)))
            except (Gone, RuntimeError, OSError, ValueError) as e:
                print("Suche fehlgeschlagen:", q, page, e)
                break
            ok += page == 1
            hits = (res.get("suchergebnis") or {}).get("ergebnisliste") or []
            for h in hits:
                found[h["referenznummer"]] = h
            time.sleep(1)
            if len(hits) < 25:
                break
    if ok < len(QUERIES) / 2:
        sys.exit("Arbeitsagentur nicht erreichbar, stellen.js bleibt unverändert.")

    added = removed = 0
    seen = {(j["title"], j["employer"], j["city"]) for j in jobs.values() if j["active"]}
    for ref, h in found.items():
        id_ = re.sub(r"[^A-Za-z0-9_-]", "_", re.sub(r"-S$", "", ref))
        title = h.get("stellenangebotsTitel") or h.get("hauptberuf") or ""
        if id_ in jobs or SKIP.search(title) or not category(clean(title)):
            continue
        try:
            j = convert(ref, state(BASE + "jobdetail/" + urllib.parse.quote(ref))["jobdetail"], h.get("entfernung") or 0, today)
        except (Gone, RuntimeError, OSError, ValueError, KeyError) as e:
            print("Übersprungen:", ref, e)
            continue
        time.sleep(1)
        key = (j["title"], j["employer"], j["city"])
        if key not in seen:
            seen.add(key)
            jobs[id_] = j
            added += 1

    # Bestehende Stellen prüfen: die am längsten nicht geprüften zuerst
    for j in sorted((j for j in jobs.values() if j["active"] and j["lastSeen"] < today), key=lambda j: j["lastSeen"])[:150]:
        if j["deadline"] and j["deadline"] < today:
            j["active"] = False
            removed += 1
            continue
        try:
            if not state(j["url"]).get("jobdetail"):
                raise RuntimeError("keine Angaben")
            j["lastSeen"] = today
        except Gone:
            j["active"] = False
            removed += 1
        except (RuntimeError, OSError, ValueError) as e:
            print("Nicht prüfbar:", j["url"], e)
        time.sleep(1)

    limit = (dt.date.today() - dt.timedelta(days=90)).isoformat()
    keep = {i: j for i, j in jobs.items() if j["active"] or j["lastSeen"] > limit}
    with open("stellen.js", "w", encoding="utf-8") as f:
        f.write("window.STELLEN = " + json.dumps(dict(updated=today, items=keep), ensure_ascii=False, indent=1).replace("<", "\\u003c") + ";\n")
    print(dict(aktiv=sum(j["active"] for j in keep.values()), neu=added, entfallen=removed))


if __name__ == "__main__":
    main()
