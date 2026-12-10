"""Load a starter library of common garden crops with seed-saving guidance.

Figures are widely used home seed-saving guidelines (isolation distances,
minimum populations, typical storage life and germination conditions). They
are conservative defaults for a community seed library; staff can edit any
crop in the admin to match local practice.
"""

from django.db import migrations

CROPS = [
    {
        "name": "Tomato",
        "botanical_name": "Solanum lycopersicum",
        "family": "Solanaceae",
        "code": "TOM",
        "emoji": "🍅",
        "pollination": "self",
        "life_cycle": "annual",
        "difficulty": "easy",
        "cross_group": "other tomato varieties",
        "isolation_distance_m": 3,
        "min_plants": 3,
        "viability_years": 4,
        "germ_days_min": 5,
        "germ_days_max": 10,
        "germ_temp_c_min": 21,
        "germ_temp_c_max": 29,
        "seed_saving_tips": (
            "Pick fully ripe fruit from several healthy plants. Scoop the seeds into a jar "
            "with a little water and let them ferment for 2–4 days, then rinse and dry on a "
            "plate. Potato-leaf and older heirloom types cross more readily; give them extra room."
        ),
    },
    {
        "name": "Pepper",
        "botanical_name": "Capsicum annuum",
        "family": "Solanaceae",
        "code": "PEP",
        "emoji": "🌶️",
        "pollination": "self",
        "life_cycle": "annual",
        "difficulty": "intermediate",
        "cross_group": "other Capsicum annuum peppers, sweet or hot",
        "isolation_distance_m": 150,
        "min_plants": 3,
        "viability_years": 2,
        "germ_days_min": 7,
        "germ_days_max": 14,
        "germ_temp_c_min": 24,
        "germ_temp_c_max": 30,
        "seed_saving_tips": (
            "Peppers self-pollinate but bees cross them often. Bag a few blossoms before they "
            "open, or grow one variety only. Let fruit ripen to full color, then dry the seeds "
            "on a plate. Wear gloves for hot peppers."
        ),
    },
    {
        "name": "Eggplant",
        "botanical_name": "Solanum melongena",
        "family": "Solanaceae",
        "code": "EGG",
        "emoji": "🍆",
        "pollination": "self",
        "life_cycle": "annual",
        "difficulty": "intermediate",
        "cross_group": "other eggplant varieties",
        "isolation_distance_m": 15,
        "min_plants": 3,
        "viability_years": 4,
        "germ_days_min": 7,
        "germ_days_max": 14,
        "germ_temp_c_min": 24,
        "germ_temp_c_max": 30,
        "seed_saving_tips": (
            "Leave fruit on the plant until it turns dull and hard, well past eating stage. "
            "Grate or blend the flesh in water; good seed sinks. Rinse and dry thoroughly."
        ),
    },
    {
        "name": "Bean",
        "botanical_name": "Phaseolus vulgaris",
        "family": "Fabaceae",
        "code": "BEA",
        "emoji": "🫘",
        "pollination": "self",
        "life_cycle": "annual",
        "difficulty": "easy",
        "cross_group": "other common bean varieties (bush, pole, dry)",
        "isolation_distance_m": 3,
        "min_plants": 6,
        "viability_years": 3,
        "germ_days_min": 6,
        "germ_days_max": 10,
        "germ_temp_c_min": 21,
        "germ_temp_c_max": 29,
        "seed_saving_tips": (
            "Let pods dry brown and rattly on the plant. Shell, then dry the beans another week. "
            "Freeze for 48 hours before storing to stop bean weevils. Skip plants with "
            "spotted pods: some bean diseases travel on seed."
        ),
    },
    {
        "name": "Pea",
        "botanical_name": "Pisum sativum",
        "family": "Fabaceae",
        "code": "PEA",
        "emoji": "🫛",
        "pollination": "self",
        "life_cycle": "annual",
        "difficulty": "easy",
        "cross_group": "other pea varieties",
        "isolation_distance_m": 3,
        "min_plants": 6,
        "viability_years": 3,
        "germ_days_min": 5,
        "germ_days_max": 10,
        "germ_temp_c_min": 15,
        "germ_temp_c_max": 24,
        "seed_saving_tips": (
            "Set aside a few plants and don't pick them. When the pods are dry and papery, "
            "shell and dry the peas for another week before storing."
        ),
    },
    {
        "name": "Lettuce",
        "botanical_name": "Lactuca sativa",
        "family": "Asteraceae",
        "code": "LET",
        "emoji": "🥬",
        "pollination": "self",
        "life_cycle": "annual",
        "difficulty": "easy",
        "cross_group": "other lettuce varieties and wild lettuce",
        "isolation_distance_m": 3,
        "min_plants": 6,
        "viability_years": 3,
        "germ_days_min": 2,
        "germ_days_max": 7,
        "germ_temp_c_min": 16,
        "germ_temp_c_max": 21,
        "seed_saving_tips": (
            "Let the slowest plants to bolt go to seed. When the heads turn fluffy, bend the stalk "
            "into a paper bag and shake daily. Lettuce seed sulks above 27 °C, so test it somewhere cool."
        ),
    },
    {
        "name": "Summer squash & pumpkin (C. pepo)",
        "botanical_name": "Cucurbita pepo",
        "family": "Cucurbitaceae",
        "code": "SQP",
        "emoji": "🎃",
        "pollination": "insect",
        "life_cycle": "annual",
        "difficulty": "intermediate",
        "cross_group": "other C. pepo squash (zucchini, acorn, delicata, most pumpkins)",
        "isolation_distance_m": 800,
        "min_plants": 6,
        "viability_years": 4,
        "germ_days_min": 4,
        "germ_days_max": 10,
        "germ_temp_c_min": 24,
        "germ_temp_c_max": 32,
        "seed_saving_tips": (
            "Bees cross squash freely. Hand-pollinate: tape a male and a female flower shut the "
            "evening before they open, transfer pollen next morning, tape the female shut again "
            "and mark it. Let the fruit mature fully, then scoop, rinse and dry the seeds."
        ),
    },
    {
        "name": "Winter squash (C. maxima)",
        "botanical_name": "Cucurbita maxima",
        "family": "Cucurbitaceae",
        "code": "SQM",
        "emoji": "🎃",
        "pollination": "insect",
        "life_cycle": "annual",
        "difficulty": "intermediate",
        "cross_group": "other C. maxima squash (Hubbard, buttercup, kabocha, banana)",
        "isolation_distance_m": 800,
        "min_plants": 6,
        "viability_years": 4,
        "germ_days_min": 4,
        "germ_days_max": 10,
        "germ_temp_c_min": 24,
        "germ_temp_c_max": 32,
        "seed_saving_tips": (
            "Hand-pollinate and tape the flowers, as for other squash. Cure the fruit for a few "
            "weeks after harvest before taking out the seed for plumper, longer-lived seed."
        ),
    },
    {
        "name": "Butternut squash (C. moschata)",
        "botanical_name": "Cucurbita moschata",
        "family": "Cucurbitaceae",
        "code": "SQB",
        "emoji": "🎃",
        "pollination": "insect",
        "life_cycle": "annual",
        "difficulty": "intermediate",
        "cross_group": "other C. moschata squash (butternut, cheese pumpkins, Seminole)",
        "isolation_distance_m": 800,
        "min_plants": 6,
        "viability_years": 4,
        "germ_days_min": 4,
        "germ_days_max": 10,
        "germ_temp_c_min": 24,
        "germ_temp_c_max": 32,
        "seed_saving_tips": (
            "Hand-pollinate and tape the flowers. Store the fruit a month before removing seed; "
            "the seed keeps filling out inside the squash."
        ),
    },
    {
        "name": "Cucumber",
        "botanical_name": "Cucumis sativus",
        "family": "Cucurbitaceae",
        "code": "CUC",
        "emoji": "🥒",
        "pollination": "insect",
        "life_cycle": "annual",
        "difficulty": "intermediate",
        "cross_group": "other cucumbers (not melons or squash)",
        "isolation_distance_m": 800,
        "min_plants": 6,
        "viability_years": 5,
        "germ_days_min": 3,
        "germ_days_max": 10,
        "germ_temp_c_min": 24,
        "germ_temp_c_max": 32,
        "seed_saving_tips": (
            "Leave a fruit on the vine until it turns yellow-brown and soft. Ferment the seeds "
            "for 1–3 days like tomatoes, rinse, and dry."
        ),
    },
    {
        "name": "Melon",
        "botanical_name": "Cucumis melo",
        "family": "Cucurbitaceae",
        "code": "MEL",
        "emoji": "🍈",
        "pollination": "insect",
        "life_cycle": "annual",
        "difficulty": "intermediate",
        "cross_group": "other melons (cantaloupe, honeydew, Asian melons)",
        "isolation_distance_m": 800,
        "min_plants": 6,
        "viability_years": 5,
        "germ_days_min": 4,
        "germ_days_max": 10,
        "germ_temp_c_min": 24,
        "germ_temp_c_max": 32,
        "seed_saving_tips": (
            "Seed is ready when the melon is ripe to eat. Rinse the seeds in a sieve and dry them well."
        ),
    },
    {
        "name": "Watermelon",
        "botanical_name": "Citrullus lanatus",
        "family": "Cucurbitaceae",
        "code": "WAT",
        "emoji": "🍉",
        "pollination": "insect",
        "life_cycle": "annual",
        "difficulty": "intermediate",
        "cross_group": "other watermelons and citron melons",
        "isolation_distance_m": 800,
        "min_plants": 6,
        "viability_years": 4,
        "germ_days_min": 4,
        "germ_days_max": 12,
        "germ_temp_c_min": 24,
        "germ_temp_c_max": 32,
        "seed_saving_tips": (
            "Save seed from fruit that is ripe to eat; only the dark, mature seeds are viable. Rinse and dry."
        ),
    },
    {
        "name": "Corn",
        "botanical_name": "Zea mays",
        "family": "Poaceae",
        "code": "COR",
        "emoji": "🌽",
        "pollination": "wind",
        "life_cycle": "annual",
        "difficulty": "advanced",
        "cross_group": "other corn of any kind (sweet, flint, flour, popcorn)",
        "isolation_distance_m": 1600,
        "min_plants": 100,
        "viability_years": 2,
        "germ_days_min": 4,
        "germ_days_max": 10,
        "germ_temp_c_min": 21,
        "germ_temp_c_max": 30,
        "seed_saving_tips": (
            "Corn pollen travels on the wind, and small plantings lose vigor over generations. "
            "Grow at least 100 plants in a block, or bag ears and hand-pollinate. Corn that "
            "tassels two weeks apart from a neighbor's won't cross."
        ),
    },
    {
        "name": "Sunflower",
        "botanical_name": "Helianthus annuus",
        "family": "Asteraceae",
        "code": "SUN",
        "emoji": "🌻",
        "pollination": "insect",
        "life_cycle": "annual",
        "difficulty": "intermediate",
        "cross_group": "other sunflowers, including wild sunflowers",
        "isolation_distance_m": 800,
        "min_plants": 10,
        "viability_years": 5,
        "germ_days_min": 5,
        "germ_days_max": 10,
        "germ_temp_c_min": 21,
        "germ_temp_c_max": 30,
        "seed_saving_tips": (
            "Cover heads with a paper bag or net once the petals drop to keep birds off. Cut when "
            "the back of the head turns brown, hang to dry, then rub the seeds out."
        ),
    },
    {
        "name": "Basil",
        "botanical_name": "Ocimum basilicum",
        "family": "Lamiaceae",
        "code": "BAS",
        "emoji": "🌿",
        "pollination": "insect",
        "life_cycle": "annual",
        "difficulty": "easy",
        "cross_group": "other basil varieties",
        "isolation_distance_m": 45,
        "min_plants": 6,
        "viability_years": 5,
        "germ_days_min": 5,
        "germ_days_max": 10,
        "germ_temp_c_min": 21,
        "germ_temp_c_max": 29,
        "seed_saving_tips": (
            "Let a few plants flower. When the flower spikes turn brown, cut and dry them, then "
            "crush over a bowl and sieve out the tiny black seeds."
        ),
    },
    {
        "name": "Kale, cabbage & broccoli (B. oleracea)",
        "botanical_name": "Brassica oleracea",
        "family": "Brassicaceae",
        "code": "BRO",
        "emoji": "🥦",
        "pollination": "insect",
        "life_cycle": "biennial",
        "difficulty": "advanced",
        "cross_group": ("other B. oleracea (kale, cabbage, broccoli, cauliflower, collards, kohlrabi)"),
        "isolation_distance_m": 800,
        "min_plants": 20,
        "viability_years": 4,
        "germ_days_min": 3,
        "germ_days_max": 10,
        "germ_temp_c_min": 18,
        "germ_temp_c_max": 29,
        "seed_saving_tips": (
            "Most flower in their second year after a winter. They need insects and other "
            "plants of the same variety to set seed, so save from 20 or more plants. Harvest "
            "when pods turn tan and seeds rattle."
        ),
    },
    {
        "name": "Radish",
        "botanical_name": "Raphanus sativus",
        "family": "Brassicaceae",
        "code": "RAD",
        "emoji": "🌱",
        "pollination": "insect",
        "life_cycle": "annual",
        "difficulty": "intermediate",
        "cross_group": "other radishes, including daikon and wild radish",
        "isolation_distance_m": 800,
        "min_plants": 12,
        "viability_years": 4,
        "germ_days_min": 3,
        "germ_days_max": 7,
        "germ_temp_c_min": 18,
        "germ_temp_c_max": 29,
        "seed_saving_tips": (
            "Let spring radishes bolt. Pick pods when they are dry and corky, then crush them "
            "to free the seed. The young green pods are tasty too."
        ),
    },
    {
        "name": "Spinach",
        "botanical_name": "Spinacia oleracea",
        "family": "Amaranthaceae",
        "code": "SPI",
        "emoji": "🥬",
        "pollination": "wind",
        "life_cycle": "annual",
        "difficulty": "advanced",
        "cross_group": "other spinach varieties",
        "isolation_distance_m": 1600,
        "min_plants": 30,
        "viability_years": 3,
        "germ_days_min": 7,
        "germ_days_max": 14,
        "germ_temp_c_min": 10,
        "germ_temp_c_max": 21,
        "seed_saving_tips": (
            "Spinach has separate male and female plants and its pollen drifts far. Grow a large "
            "block and pull the earliest-bolting plants before they flower."
        ),
    },
    {
        "name": "Beet & chard",
        "botanical_name": "Beta vulgaris",
        "family": "Amaranthaceae",
        "code": "BET",
        "emoji": "🌱",
        "pollination": "wind",
        "life_cycle": "biennial",
        "difficulty": "advanced",
        "cross_group": "other beets, Swiss chard and sugar beets",
        "isolation_distance_m": 1600,
        "min_plants": 20,
        "viability_years": 4,
        "germ_days_min": 5,
        "germ_days_max": 14,
        "germ_temp_c_min": 18,
        "germ_temp_c_max": 29,
        "seed_saving_tips": (
            "Beets and chard flower in their second year and the wind carries their pollen a "
            "long way. Each corky 'seed' is a cluster of several seeds."
        ),
    },
    {
        "name": "Okra",
        "botanical_name": "Abelmoschus esculentus",
        "family": "Malvaceae",
        "code": "OKR",
        "emoji": "🌱",
        "pollination": "insect",
        "life_cycle": "annual",
        "difficulty": "intermediate",
        "cross_group": "other okra varieties",
        "isolation_distance_m": 150,
        "min_plants": 6,
        "viability_years": 2,
        "germ_days_min": 7,
        "germ_days_max": 14,
        "germ_temp_c_min": 24,
        "germ_temp_c_max": 32,
        "seed_saving_tips": (
            "Leave a few pods on the plant until they dry and split. Okra seed loses vigor "
            "quickly, so test it every year."
        ),
    },
    {
        "name": "Carrot",
        "botanical_name": "Daucus carota",
        "family": "Apiaceae",
        "code": "CAR",
        "emoji": "🥕",
        "pollination": "insect",
        "life_cycle": "biennial",
        "difficulty": "advanced",
        "cross_group": "other carrots and wild Queen Anne's lace",
        "isolation_distance_m": 800,
        "min_plants": 30,
        "viability_years": 3,
        "germ_days_min": 7,
        "germ_days_max": 21,
        "germ_temp_c_min": 18,
        "germ_temp_c_max": 27,
        "seed_saving_tips": (
            "Carrots flower in their second year and cross with wild Queen Anne's lace, which "
            "turns roots white and woody. Save from at least 30 roots."
        ),
    },
    {
        "name": "Onion",
        "botanical_name": "Allium cepa",
        "family": "Amaryllidaceae",
        "code": "ONI",
        "emoji": "🧅",
        "pollination": "insect",
        "life_cycle": "biennial",
        "difficulty": "advanced",
        "cross_group": "other bulb onions and shallots grown from seed",
        "isolation_distance_m": 800,
        "min_plants": 20,
        "viability_years": 1,
        "germ_days_min": 7,
        "germ_days_max": 12,
        "germ_temp_c_min": 18,
        "germ_temp_c_max": 24,
        "seed_saving_tips": (
            "Replant stored bulbs in spring to flower. Onion seed is short-lived: lend it the "
            "season after harvest and test it before every season."
        ),
    },
]


def load_crops(apps, schema_editor):
    Crop = apps.get_model("catalog", "Crop")
    for data in CROPS:
        Crop.objects.update_or_create(code=data["code"], defaults=data)


def unload_crops(apps, schema_editor):
    Crop = apps.get_model("catalog", "Crop")
    Crop.objects.filter(code__in=[c["code"] for c in CROPS], varieties__isnull=True).delete()


class Migration(migrations.Migration):
    dependencies = [("catalog", "0001_initial")]

    operations = [migrations.RunPython(load_crops, unload_crops)]
