import logging
from pathlib import Path

from django.contrib import messages
from django.db.models import Count, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.translation import gettext as _, ngettext
from django_ratelimit.decorators import ratelimit

from . import moria
from .context_processors import NAVBAR_CATEGORIES, is_promoted
from .forms import ContactForm
from .models import Announcement, Category, Document, Section
from .notifications import send_contact_notification

security_log = logging.getLogger("content.security")


def _client_ip(request) -> str:
    """Best-effort client IP for the security log.

    X-Forwarded-For is attacker-controlled unless a proxy you own rewrites it,
    so the value is only ever logged, never used for an access decision.
    """
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()[:45]
    return request.META.get("REMOTE_ADDR", "?")


# Icon shown on the home page card for each section. Sections without an entry
# fall back to a generic folder, so adding a Section never leaves a blank card.
SECTION_ICONS = {
    Section.PANELLINIES: "school",
    Section.ASKISEIS: "assignment",
    Section.EBOOKS: "menu_book",
    Section.XRISIMA: "engineering",
    Section.TRITOVATHMIA: "account_balance",
}


# Hero banner slideshow. The files are CC0 photographs cropped to 1920x900 —
# see Frontend/static/img/hero/CREDITS.md.
HERO_SLIDES = [
    {"src": "img/hero/ship.jpg", "alt": _("Φορτηγό πλοίο στη θάλασσα")},
    {"src": "img/hero/wind.jpg", "alt": _("Θαλάσσιο αιολικό πάρκο στο ηλιοβασίλεμα")},
    {"src": "img/hero/study.jpg", "alt": _("Μαθητής διαβάζει βιβλίο κρατώντας σημειώσεις")},
]


def _category_cards(categories):
    """Categories with the material count each card shows under its name.

    A category answers for its uploaded files *and* links, its own and its
    subcategories'. Counting only its own documents made every category here
    read "0 αρχεία" even when it held a dozen links.
    """
    cards = (
        categories
        .annotate(
            doc_count=Count(
                "documents", filter=Q(documents__is_active=True), distinct=True
            ),
            link_count=Count("links", filter=Q(links__is_active=True), distinct=True),
            child_doc_count=Count(
                "children__documents",
                filter=Q(children__documents__is_active=True),
                distinct=True,
            ),
            child_link_count=Count(
                "children__links",
                filter=Q(children__links__is_active=True),
                distinct=True,
            ),
        )
        .prefetch_related("children")
    )
    for card in cards:
        files = card.doc_count + card.child_doc_count
        links_here = card.link_count + card.child_link_count
        card.item_count = files + links_here
        # Say what the things actually are rather than calling a link a file.
        if card.item_count == 0:
            card.item_label = _("Χωρίς υλικό ακόμη")
        elif not links_here:
            card.item_label = ngettext("αρχείο", "αρχεία", files)
        elif not files:
            card.item_label = ngettext("σύνδεσμος", "σύνδεσμοι", links_here)
        else:
            card.item_label = ngettext("στοιχείο", "στοιχεία", card.item_count)
    return cards


def home(request):
    latest = Announcement.objects.filter(published=True)[:3]
    # Built from Section itself so the cards always match the navbar, and a new
    # section shows up on the home page without a second edit here.
    cards = [
        {"section": value, "icon": SECTION_ICONS.get(value, "folder"), "label": label}
        for value, label in Section.choices
    ]
    # What a returning student actually wants: what went up since last time.
    recent = (
        Document.objects.filter(is_active=True, category__is_active=True)
        .select_related("category")
        .order_by("-uploaded_at")[:6]
    )
    return render(
        request,
        "content/home.html",
        {
            "announcements": latest,
            "cards": cards,
            "hero_slides": HERO_SLIDES,
            "recent_documents": recent,
            "moria": _moria_form({}),
        },
    )


def _moria_form(query):
    """What the points form shows, filled in from the query string if any."""
    choices = [
        {
            "value": f"{kind}-{group}",
            "kind": kind,
            "label": label,
            "subjects": subjects,
            "specials": moria.special_for(kind, group),
        }
        for kind, groups in moria.GROUPS.items()
        for group, (label, subjects) in groups.items()
    ]
    # An unknown field in the address falls back to the first one.
    chosen = next((c for c in choices if c["value"] == query.get("omada")), choices[0])

    def field(name, label, required):
        text = query.get(name, "").strip()[:10]
        grade = moria.parse_grade(text)
        wrong = grade is None and (text or (required and "omada" in query))
        return {
            "name": name,
            "label": label,
            "value": text,
            "grade": grade,
            "error": _("Γράψε βαθμό από 0 έως 20, π.χ. 15,5") if wrong else "",
        }

    grades = [
        field(f"v{number}", label, True)
        for number, label in enumerate(chosen["subjects"], start=1)
    ]
    specials = [
        field(key, label, False) | {"offered": key in chosen["specials"]}
        for key, label in moria.SPECIAL_SUBJECTS.items()
    ]
    offered = [f for f in specials if f["offered"]]
    return {
        "kinds": [("epal", "ΕΠΑΛ"), ("gel", "ΓΕΛ")],
        "choices": choices,
        "chosen": chosen,
        "grades": grades,
        "specials": specials,
        "specials_open": any(f["value"] for f in offered),
        "valid": all(f["grade"] is not None for f in grades)
        and not any(f["error"] for f in offered),
    }


def moria_view(request):
    """Entry points per school, against last year's bases.

    A plain GET form: it works without JavaScript, the result can be
    bookmarked, and nothing is written to the database.
    """
    form = _moria_form(request.GET)
    context = {
        "moria": form,
        "weights_year": moria.data()["weights_year"],
        "base_year": moria.data()["base_year"],
    }
    if form["valid"]:
        kind, group = form["chosen"]["value"].split("-")
        mean, results = moria.evaluate(
            kind,
            group,
            [f["grade"] for f in form["grades"]],
            {f["name"]: f["grade"] for f in form["specials"] if f["grade"] is not None},
        )
        context["mean"] = mean
        context["total"] = len(results)
        context["passed"] = sum(r["status"] == moria.PASS for r in results)
        context["result_groups"] = [
            {
                "status": status,
                "title": title,
                "open": status in (moria.PASS, moria.CLOSE),
                "schools": [r for r in results if r["status"] == status],
            }
            for status, title in moria.STATUS_LABELS.items()
        ]
    return render(request, "content/moria.html", context)


def section_view(request, section):
    if section not in Section.values:
        raise Http404
    label = Section(section).label
    promoted = [name for home, name in NAVBAR_CATEGORIES if home == section]
    roots = _category_cards(
        Category.objects.filter(
            section=section, parent__isnull=True, is_active=True
        ).exclude(name__in=promoted)
    )
    elsewhere = Category.objects.filter(section=section).filter(
        Q(name__in=promoted, parent__isnull=True) | Q(parent__name__in=promoted)
    )
    loose_docs = (
        Document.objects.filter(is_active=True, category__section=section)
        .exclude(category__in=elsewhere)
        .select_related("category")[:100]
    )
    return render(
        request,
        "content/section.html",
        {"section": section, "section_label": label, "roots": roots, "documents": loose_docs},
    )


def category_view(request, slug):
    category = get_object_or_404(Category, slug=slug, is_active=True)
    # Subcategories get a card each and keep their material on their own page;
    # only what is filed directly under this category is listed here.
    subcategories = _category_cards(category.children.filter(is_active=True))
    documents = category.documents.filter(is_active=True).select_related("category")
    links = category.links.filter(is_active=True)
    return render(
        request,
        "content/category.html",
        {
            "category": category,
            "promoted": is_promoted(category),
            "subcategories": subcategories,
            "documents": documents,
            "links": links,
        },
    )


def profile(request):
    """The teacher's professional profile.

    Everything here is public-facing detail from his CV. The private parts —
    home address, mobile number, date of birth, military and licence numbers,
    degree marks — are deliberately not published; students and parents have no
    need for them and they are exactly what identity theft feeds on. Contact
    goes through the form instead.
    """
    specialisations = [
        _("Σχεδίαση αγωνιστικών οχημάτων"),
        _("Δυναμική οχήματος"),
        _("Ενεργειακά & περιβαλλοντικά έργα"),
        _("Ανεμογεννήτριες & αιολικά πάρκα"),
        _("Φωτοβολταϊκά συστήματα"),
        _("Δίκτυα φυσικού αερίου"),
        _("Συστήματα CAD – CAM"),
        _("AutoCAD (ECDL CAD)"),
        _("Βιομηχανική παραγωγή & ποιοτικός έλεγχος"),
        _("Θερμαντικός & ψυκτικός εξοπλισμός"),
        _("SAP R/3"),
        _("Αγγλικά"),
    ]
    return render(
        request,
        "content/profile.html",
        {"specialisations": specialisations},  # portrait comes from the context processor
    )


def announcements(request):
    items = Announcement.objects.filter(published=True)
    return render(request, "content/announcements.html", {"announcements": items})


def announcement_detail(request, slug):
    item = get_object_or_404(Announcement, slug=slug, published=True)
    return render(request, "content/announcement_detail.html", {"announcement": item})


@ratelimit(key="ip", rate="5/h", method="POST", block=False)
def contact(request):
    if request.method == "POST":
        if getattr(request, "limited", False):
            # Silent throttle: the honeypot stops naive bots, this stops the
            # ones that fill the form correctly and hammer it.
            security_log.warning(
                "Contact form rate limit hit from %s", _client_ip(request)
            )
            message = _(
                "Έχεις στείλει πολλά μηνύματα. Δοκίμασε ξανά σε λίγη ώρα."
            )
            if request.htmx:
                return render(
                    request, "content/partials/contact_success.html", {"message": message}
                )
            messages.error(request, message)
            return redirect("content:contact")

        form = ContactForm(request.POST)
        if form.is_valid():
            message = form.save()
            # Saved first, emailed second: if the mail server is unreachable the
            # message is still safe in the admin.
            send_contact_notification(message, request=request)
            success = _("Το μήνυμά σας στάλθηκε! Θα λάβετε απάντηση σύντομα.")
            if request.htmx:
                return render(
                    request, "content/partials/contact_success.html", {"message": success}
                )
            messages.success(request, success)
            return redirect("content:contact")
        # Invalid: re-render just the form for HTMX, full page otherwise.
        if request.htmx:
            return render(request, "content/partials/contact_form.html", {"form": form})
    else:
        form = ContactForm()
    return render(request, "content/contact.html", {"form": form})


def download(request, pk):
    """Protected download: streams a file that lives outside the web root.

    The stored disk name is a random UUID; we send it back to the browser
    under its real, human-readable filename.
    """
    document = get_object_or_404(Document, pk=pk, is_active=True)
    try:
        file_handle = document.file.open("rb")
    except FileNotFoundError:
        # A row pointing at a file that is gone is worth knowing about.
        security_log.warning(
            "Document %s references a missing file %s", document.pk, document.file.name
        )
        raise Http404(_("Το αρχείο δεν βρέθηκε."))

    download_name = Path(document.original_filename or document.file.name).name
    response = FileResponse(file_handle, as_attachment=True, filename=download_name)
    if document.content_type:
        response["Content-Type"] = document.content_type
    # Belt and braces: always a download, never rendered in the visitor's tab,
    # and never sniffed into something executable.
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox; default-src 'none'"
    return response
