"""Crawler-facing pages for the public directory.

The web app is a client-rendered SPA, so every URL used to share one <title> and an empty body. vercel.json rewrites
/find, /physios/:id, /clinics/:id and /sitemap.xml here. We fetch the built SPA shell (spa.html) from the web origin,
swap in the page's own title, description, canonical, Open Graph and JSON-LD, and put a plain-HTML summary inside
#root. The SPA replaces that summary when it mounts, so people see the normal app; crawlers see real content.
"""

import html
import json
import logging
import re
import time
import uuid
from xml.sax.saxutils import escape as xml_escape

import httpx
from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on

from app.core.deps import DB
from app.models.clinic import Branch, Clinic, PhysioProfile
from app.models.scheduling import Availability
from app.models.user import User
from app.routers.physios import _public_filter, clinic_page, detail

log = logging.getLogger(__name__)
router = APIRouter(prefix="/seo", tags=["seo"], include_in_schema=False)

SITE = "https://www.physionexs.com"
SHELL_URL = f"{SITE}/spa.html"
SHELL_TTL = 60  # seconds; kept short because each web deploy changes the asset hashes inside the shell
_shell: dict = {"html": None, "at": 0.0}


def _fetch_shell() -> str:
    """The built SPA shell, cached; on a fetch error the last good copy is reused."""
    now = time.monotonic()
    if _shell["html"] and now - _shell["at"] < SHELL_TTL:
        return _shell["html"]
    try:
        r = httpx.get(SHELL_URL, timeout=5)
        r.raise_for_status()
        if 'id="root"' not in r.text:
            raise ValueError("shell has no #root")
        _shell.update(html=r.text, at=now)
    except Exception:  # noqa: BLE001
        log.exception("could not fetch the SPA shell")
        if not _shell["html"]:
            raise HTTPException(502, "Page temporarily unavailable") from None
    return _shell["html"]


def _attr(value: str) -> str:
    return html.escape(value, quote=True)


def _set_meta(page: str, attr: str, key: str, content: str) -> str:
    pattern = re.compile(rf'(<meta {attr}="{re.escape(key)}" content=")[^"]*(")')
    return pattern.sub(lambda m: m.group(1) + _attr(content) + m.group(2), page, count=1)


def render_page(shell: str, *, path: str, title: str, description: str, body: str, json_ld: dict | None = None, noindex: bool = False) -> str:
    """Shell with this page's head tags and a crawler-readable body. All inputs are plain text except body (HTML)."""
    url = SITE + path
    page = re.sub(r"<title>.*?</title>", lambda _: f"<title>{html.escape(title)}</title>", shell, count=1, flags=re.S)
    page = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + _attr(url) + m.group(2), page, count=1)
    page = _set_meta(page, "name", "description", description)
    for key, value in (("og:url", url), ("og:title", title), ("og:description", description)):
        page = _set_meta(page, "property", key, value)
    for key, value in (("twitter:title", title), ("twitter:description", description)):
        page = _set_meta(page, "name", key, value)
    extra = ""
    if json_ld:
        extra += '<script type="application/ld+json">' + json.dumps(json_ld, ensure_ascii=False).replace("</", "<\\/") + "</script>"
    if noindex:
        extra += '<meta name="robots" content="noindex" />'
    page = page.replace("</head>", extra + "</head>", 1)
    root = f'<div id="root"><div class="mx-auto max-w-3xl px-4 py-10">{body}</div></div>'
    return page.replace('<div id="root"></div>', root, 1)


def _html(page: str, status: int = 200) -> Response:
    # Short CDN cache, no stale-while-revalidate: after a web deploy a stale copy would point at deleted assets.
    return Response(page, status_code=status, media_type="text/html; charset=utf-8", headers={"Cache-Control": "public, max-age=0, s-maxage=60"})


def _not_found(path: str) -> Response:
    body = '<h1>Page not found</h1><p><a href="/find">Find a physiotherapist</a></p>'
    return _html(render_page(_fetch_shell(), path=path, title="Not found · Physionexs", description="This page is not available.", body=body, noindex=True), 404)


def _place(area: str | None, city: str | None) -> str:
    return ", ".join(p for p in (area, city) if p)


def _rupees(paise: int | None) -> str | None:
    return f"₹{paise // 100:,}" if paise else None


def _clip(text: str, n: int = 155) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[: n - 1].rsplit(" ", 1)[0] + "…"


def _public_physio_ids(db: DB) -> list[uuid.UUID]:
    q = (
        select(User.id)
        .join(PhysioProfile, PhysioProfile.user_id == User.id)
        .join(Availability, Availability.physio_user_id == User.id)
        .join(Branch, Branch.id == Availability.branch_id)
        .join(Clinic, Clinic.id == Branch.clinic_id)
        .where(_public_filter())
        .distinct()
    )
    return list(db.scalars(q))


def _public_clinic_ids(db: DB) -> list[uuid.UUID]:
    """Clinics with at least one bookable verified physio; an empty clinic page is thin content."""
    q = (
        select(Clinic.id)
        .join(Branch, Branch.clinic_id == Clinic.id)
        .join(Availability, Availability.branch_id == Branch.id)
        .join(User, User.id == Availability.physio_user_id)
        .join(PhysioProfile, PhysioProfile.user_id == User.id)
        .where(_public_filter())
        .distinct()
    )
    return list(db.scalars(q))


@router.get("/sitemap.xml")
def sitemap(db: DB) -> Response:
    urls = [("/", "weekly", "1.0"), ("/find", "daily", "0.9")]
    urls += [(f"/clinics/{cid}", "weekly", "0.7") for cid in sorted(_public_clinic_ids(db), key=str)]
    urls += [(f"/physios/{pid}", "weekly", "0.8") for pid in sorted(_public_physio_ids(db), key=str)]
    urls += [("/terms", "yearly", "0.2"), ("/privacy", "yearly", "0.2")]
    rows = "".join(f"<url><loc>{xml_escape(SITE + p)}</loc><changefreq>{f}</changefreq><priority>{pr}</priority></url>" for p, f, pr in urls)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{rows}</urlset>'
    return Response(xml, media_type="application/xml", headers={"Cache-Control": "public, max-age=0, s-maxage=3600"})


@router.get("/find")
def find_page(db: DB) -> Response:
    title = "Find a physiotherapist near you · Physionexs"
    description = "Search verified physiotherapists by problem, speciality or city. See fees, timings and reviews, and book in-clinic or online."
    rows = db.execute(
        select(User.id, User.full_name, Clinic.name, Branch.area, Branch.city)
        .join(PhysioProfile, PhysioProfile.user_id == User.id)
        .join(Availability, Availability.physio_user_id == User.id)
        .join(Branch, Branch.id == Availability.branch_id)
        .join(Clinic, Clinic.id == Branch.clinic_id)
        .where(_public_filter())
        .ext(distinct_on(User.id))
        .order_by(User.id, Branch.name)
        .limit(200)
    ).all()
    cards = []
    for pid, name, clinic, area, city in sorted(rows, key=lambda r: r[1]):
        where = _place(area, city)
        cards.append(f'<li><a href="/physios/{pid}">{html.escape(name)}</a> · {html.escape(clinic)}{" · " + html.escape(where) if where else ""}</li>')
    body = (
        "<h1>Find a physiotherapist</h1>"
        f"<p>{html.escape(description)}</p>"
        + (f"<ul>{''.join(cards)}</ul>" if cards else "")
    )
    return _html(render_page(_fetch_shell(), path="/find", title=title, description=description, body=body))


@router.get("/physios/{physio_id}")
def physio_page(physio_id: str, db: DB) -> Response:
    path = f"/physios/{physio_id}"
    try:
        p = detail(uuid.UUID(physio_id), db)
    except (ValueError, HTTPException):
        return _not_found(path)
    city = p.branch.city
    title = f"{p.full_name}, physiotherapist{f' in {city}' if city else ''} · Physionexs"
    facts = [p.qualification, f"{p.experience_years} years' experience" if p.experience_years else None, ", ".join(p.specializations[:3]) or None]
    fee = _rupees(p.fee_in_clinic_paise) or _rupees(p.fee_online_paise)
    summary = f"{p.full_name} is a physiotherapist at {p.clinic_name}{f', {city}' if city else ''}."
    description = _clip(" ".join([summary, *(f + "." for f in facts if f), f"Consultation from {fee}." if fee else "", "Book online with Physionexs."]))

    items = "".join(f"<li>{html.escape(f)}</li>" for f in facts if f)
    if fee:
        items += f"<li>Consultation from {html.escape(fee)}</li>"
    if p.reviews_count:
        items += f"<li>Rated {p.rating_avg:.1f}/5 from {p.reviews_count} review{'s' if p.reviews_count != 1 else ''}</li>"
    branches = "".join(
        f'<li>{html.escape(b.name)}{" · " + html.escape(_place(b.area, b.city)) if _place(b.area, b.city) else ""}</li>' for b in p.branches
    )
    body = (
        f"<h1>{html.escape(p.full_name)}</h1>"
        f"<p>{html.escape(summary)}</p>"
        + (f"<ul>{items}</ul>" if items else "")
        + (f"<p>{html.escape(p.bio)}</p>" if p.bio else "")
        + (f"<h2>Where to see {html.escape(p.full_name.split()[0])}</h2><ul>{branches}</ul>" if branches else "")
        + f'<p><a href="/clinics/{p.clinic_id}">{html.escape(p.clinic_name)}</a> · <a href="/find">Find another physio</a></p>'
    )
    person: dict = {
        "@context": "https://schema.org",
        "@type": "Person",
        "@id": SITE + path,
        "name": p.full_name,
        "jobTitle": "Physiotherapist",
        "url": SITE + path,
        "worksFor": {"@type": "Physiotherapy", "name": p.clinic_name, "url": f"{SITE}/clinics/{p.clinic_id}"},
    }
    if p.avatar_url:
        person["image"] = p.avatar_url
    if p.qualification:
        person["hasCredential"] = p.qualification
    if p.specializations:
        person["knowsAbout"] = p.specializations
    if p.languages:
        person["knowsLanguage"] = p.languages
    return _html(render_page(_fetch_shell(), path=path, title=title, description=description, body=body, json_ld=person))


@router.get("/clinics/{clinic_id}")
def clinic_seo_page(clinic_id: str, db: DB) -> Response:
    path = f"/clinics/{clinic_id}"
    try:
        c = clinic_page(uuid.UUID(clinic_id), db)
    except (ValueError, HTTPException):
        return _not_found(path)
    cities = sorted({b.city for b in c.branches if b.city})
    where = ", ".join(cities)
    n = len(c.physios)
    title = f"{c.name}{f', {where}' if where else ''}: physiotherapists · Physionexs"
    specs = sorted({s for p in c.physios for s in p.specializations})[:4]
    description = _clip(
        f"{c.name} physiotherapy clinic{f' in {where}' if where else ''}."
        + (f" {n} verified physiotherapist{'s' if n != 1 else ''}." if n else "")
        + (f" {', '.join(specs)}." if specs else "")
        + " See timings and book online with Physionexs."
    )
    branches = "".join(
        f"<li>{html.escape(b.name)}{' · ' + html.escape(b.address or _place(b.area, b.city)) if (b.address or _place(b.area, b.city)) else ''}</li>"
        for b in c.branches
    )
    physios = "".join(f'<li><a href="/physios/{p.id}">{html.escape(p.full_name)}</a>{" · " + html.escape(p.qualification) if p.qualification else ""}</li>' for p in c.physios)
    body = (
        f"<h1>{html.escape(c.name)}</h1>"
        f"<p>{html.escape(description)}</p>"
        + (f"<h2>Branches</h2><ul>{branches}</ul>" if branches else "")
        + (f"<h2>Physiotherapists</h2><ul>{physios}</ul>" if physios else "")
        + '<p><a href="/find">Find a physiotherapist</a></p>'
    )
    org: dict = {"@context": "https://schema.org", "@type": "Physiotherapy", "@id": SITE + path, "name": c.name, "url": SITE + path}
    if c.logo_url:
        org["logo"] = c.logo_url
    if c.phone:
        org["telephone"] = c.phone
    if c.branches:
        b = c.branches[0]
        org["address"] = {"@type": "PostalAddress", "streetAddress": b.address or b.area or "", "addressLocality": b.city or "", "addressCountry": "IN"}
        if len(c.branches) > 1:
            org["department"] = [
                {"@type": "Physiotherapy", "name": f"{c.name} · {x.name}", "address": {"@type": "PostalAddress", "streetAddress": x.address or x.area or "", "addressLocality": x.city or "", "addressCountry": "IN"}}
                for x in c.branches
            ]
    return _html(render_page(_fetch_shell(), path=path, title=title, description=description, body=body, json_ld=org))
