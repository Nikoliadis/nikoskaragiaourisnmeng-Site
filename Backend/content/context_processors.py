"""Builds the navbar dropdown structure available to every template."""

from urllib.parse import unquote

from django.db.models import Prefetch
from django.utils.translation import gettext_lazy as _

from .models import Category, Section

# Categories that get their own place in the navbar, next to the sections,
# instead of sitting inside their section: neither its dropdown nor its page
# lists them. The category keeps its URL. One renamed in the admin simply falls
# back into its section.
# The no-break space decides where the two-line label breaks.
NAVBAR_CATEGORIES = {
    (Section.TRITOVATHMIA, "ΑΚΑΔΗΜΙΕΣ ΕΜΠΟΡΙΚΟΥ ΝΑΥΤΙΚΟΥ"): _(
        "Ακαδημίες Εμπορικού\N{NO-BREAK SPACE}Ναυτικού"
    ),
}


def is_promoted(category):
    """Whether a category, or the one above it, stands on its own in the navbar."""
    root = category.parent or category
    return (root.section, root.name) in NAVBAR_CATEGORIES


def navigation(request):
    """Group active top-level categories by section for the navbar dropdowns.

    Each root category carries its active subcategories, so a dropdown can show
    two levels (e.g. ΠΑΝΕΠΙΣΤΗΜΙΑ › ΠΡΟΠΤΥΧΙΑΚΑ) without a query per row.
    """
    roots = (
        Category.objects.filter(parent__isnull=True, is_active=True)
        .order_by("order", "name")
        .prefetch_related(
            Prefetch(
                "children",
                queryset=Category.objects.filter(is_active=True).order_by("order", "name"),
            )
        )
    )
    menu = {value: {"label": label, "items": []} for value, label in Section.choices}
    promoted = []
    for category in roots:
        label = NAVBAR_CATEGORIES.get((category.section, category.name))
        if label:
            children = list(category.children.all())
            pages = [category, *children]
            promoted.append(
                {
                    "label": label,
                    "url": category.get_absolute_url(),
                    "children": children,
                    # reverse() percent-encodes Greek; request.path is decoded.
                    "active": request.path
                    in {unquote(page.get_absolute_url()) for page in pages},
                }
            )
            continue
        # Ignore rows pointing at a section that no longer exists.
        if category.section in menu:
            menu[category.section]["items"].append(category)

    return {
        "nav_sections": Section,
        "nav_menu": menu,
        "nav_promoted": promoted,
    }
