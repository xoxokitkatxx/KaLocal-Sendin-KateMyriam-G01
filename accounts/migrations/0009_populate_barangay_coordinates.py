from decimal import Decimal
from django.db import migrations

# Approximate Cebu City barangay centroids verified from:
# - PhilAtlas (https://www.philatlas.com/visayas/r07/cebu-city.html)
# - Wikidata / OpenStreetMap for Cebu IT Park commercial centroid
# Any barangay in the database not listed here is intentionally left NULL
# (unverified) rather than guessed, and will be excluded from distance results.
VERIFIED_CEBU_BARANGAY_CENTROIDS = {
    'apas': (Decimal('10.337400'), Decimal('123.904400')),               # PhilAtlas
    'banilad': (Decimal('10.347600'), Decimal('123.913000')),            # PhilAtlas
    'basak san nicolas': (Decimal('10.286700'), Decimal('123.870600')),  # PhilAtlas
    'busay': (Decimal('10.361800'), Decimal('123.885000')),              # PhilAtlas
    'capitol site': (Decimal('10.316500'), Decimal('123.891500')),       # PhilAtlas
    'guadalupe': (Decimal('10.323200'), Decimal('123.883800')),          # PhilAtlas
    'it park / lahug': (Decimal('10.329700'), Decimal('123.907200')),    # Wikidata / OSM (Cebu IT Park)
    'kasambagan': (Decimal('10.324300'), Decimal('123.910100')),         # PhilAtlas
    'labangon': (Decimal('10.299100'), Decimal('123.880500')),           # PhilAtlas
    'lahug': (Decimal('10.324300'), Decimal('123.898300')),              # PhilAtlas
    'mabolo': (Decimal('10.313800'), Decimal('123.913700')),             # PhilAtlas
    'pardo': (Decimal('10.279800'), Decimal('123.855700')),              # PhilAtlas (Poblacion Pardo)
    'punta princesa': (Decimal('10.294300'), Decimal('123.870100')),     # PhilAtlas
    'sambag i': (Decimal('10.299300'), Decimal('123.893600')),           # PhilAtlas
    'sambag ii': (Decimal('10.305900'), Decimal('123.891000')),          # PhilAtlas
    'talamban': (Decimal('10.369500'), Decimal('123.917800')),           # PhilAtlas
    'tisa': (Decimal('10.301500'), Decimal('123.870500')),               # PhilAtlas
}


def populate_barangay_coordinates(apps, schema_editor):
    Location = apps.get_model('accounts', 'Location')
    unverified = []

    for loc in Location.objects.all():
        key = (loc.barangay_name or '').strip().lower()
        coords = VERIFIED_CEBU_BARANGAY_CENTROIDS.get(key)
        if coords:
            loc.latitude, loc.longitude = coords
            loc.save(update_fields=['latitude', 'longitude'])
        else:
            unverified.append(loc.barangay_name)

    if unverified:
        print(f"  [FLAG] Left NULL (unverified coordinates): {', '.join(unverified)}")


def clear_barangay_coordinates(apps, schema_editor):
    Location = apps.get_model('accounts', 'Location')
    Location.objects.update(latitude=None, longitude=None)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0008_add_location_and_vendor_pin_coordinates'),
    ]

    operations = [
        migrations.RunPython(populate_barangay_coordinates, clear_barangay_coordinates),
    ]