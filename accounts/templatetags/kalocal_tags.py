from django import template

register = template.Library()

CATEGORY_TAG_CLASSES = {
    'SERVICES': 'kl-tag',
    'Home Services': 'kl-tag',
    'GROCERY': 'kl-tag kl-tag--red',
    'Sari-Sari & Groceries': 'kl-tag kl-tag--red',
    'Sari-Sari and Groceries': 'kl-tag kl-tag--red',
    'PRODUCE': 'kl-tag kl-tag--yellow',
    'Fresh Produce': 'kl-tag kl-tag--yellow',
    'FOOD': 'kl-tag kl-tag--orange',
    'Cooked Food & Delicacies': 'kl-tag kl-tag--orange',
    'Cooked Food and Delicacies': 'kl-tag kl-tag--orange',
}


@register.filter
def category_tag_class(category):
    return CATEGORY_TAG_CLASSES.get(category, 'kl-tag kl-tag--note')


@register.filter
def initial(name):
    if not name:
        return 'K'
    return str(name).strip()[0].upper()


@register.filter
def first_name(name):
    if not name:
        return 'KaLocal'
    return str(name).strip().split()[0]

CATEGORY_LABELS = {
    'FOOD': 'Cooked Food & Delicacies',
    'PRODUCE': 'Fresh Produce',
    'GROCERY': 'Sari-Sari & Groceries',
    'SERVICES': 'Home Services',
    'OTHER': 'Other',
}

VENDOR_PIC_COLOR_CLASSES = {
    0: '',               # red / white (default .kl-vpic)
    1: 'kl-vpic--c1',    # blue / white
    2: 'kl-vpic--c2',    # orange / navy
    3: 'kl-vpic--c3',    # yellow / navy
    4: 'kl-vpic--c4',    # navy / white
}


@register.filter
def category_label(category):
    if not category:
        return 'Local Vendor'
    return CATEGORY_LABELS.get(category, category)


@register.filter
def vendor_pic_color_class(vendor_id):
    try:
        return VENDOR_PIC_COLOR_CLASSES[int(vendor_id) % 5]
    except (TypeError, ValueError):
        return ''


@register.filter
def format_count(value):
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return '0'