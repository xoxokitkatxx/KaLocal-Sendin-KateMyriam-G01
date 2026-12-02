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