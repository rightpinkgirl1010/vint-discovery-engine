"""CLIP zero-shot visual attributes used to compare what images actually show."""
import numpy as np


_CATEGORY_PROMPTS = {
    "handbag": "a product photograph of a handbag or purse",
    "shoe": "a product photograph of shoes or boots",
    "outerwear": "a product photograph of a coat or jacket",
    "dress": "a product photograph of a dress or gown",
    "knit_top": "a product photograph of a sweater or knit top",
    "hoodie": "a product photograph of a hoodie or sweatshirt",
    "top": "a product photograph of a shirt, blouse, or top",
    "pants": "a product photograph of pants or trousers",
    "skirt": "a product photograph of a skirt",
    "scarf": "a product photograph of a scarf or shawl",
    "belt": "a product photograph of a belt",
    "jewelry": "a product photograph of jewelry",
    "hat": "a product photograph of a hat or cap",
}
_GROUPS = {
    "color": {
        "black": "a black colored garment or accessory",
        "white": "a white colored garment or accessory",
        "cream": "a cream or ivory colored garment or accessory",
        "beige": "a beige colored garment or accessory",
        "tan": "a tan or camel colored garment or accessory",
        "brown": "a brown colored garment or accessory",
        "red": "a red colored garment or accessory",
        "burgundy": "a burgundy or wine colored garment or accessory",
        "orange": "an orange or rust colored garment or accessory",
        "yellow": "a yellow or mustard colored garment or accessory",
        "green": "a green or olive colored garment or accessory",
        "blue": "a blue or navy colored garment or accessory",
        "purple": "a purple or lavender colored garment or accessory",
        "pink": "a pink colored garment or accessory",
        "gray": "a gray or charcoal colored garment or accessory",
        "silver": "a silver metallic garment or accessory",
        "gold": "a gold metallic garment or accessory",
    },
    "material": {
        "knit": "a close-up showing knitted or crocheted fabric texture",
        "wool": "a close-up showing wool or cashmere fabric texture",
        "cotton": "a close-up showing cotton fabric texture",
        "silk": "a close-up showing silk fabric texture",
        "satin": "a close-up showing smooth satin fabric texture",
        "leather": "a close-up showing leather material texture",
        "suede": "a close-up showing suede material texture",
        "denim": "a close-up showing denim fabric texture",
        "velvet": "a close-up showing velvet fabric texture",
        "lace": "a close-up showing lace fabric texture",
        "linen": "a close-up showing linen fabric texture",
        "polyester": "a close-up showing synthetic polyester fabric texture",
        "nylon": "a close-up showing nylon fabric texture",
        "fur": "a close-up showing fur or faux fur texture",
        "acrylic": "a close-up showing acrylic knit fabric texture",
        "canvas": "a close-up showing canvas fabric texture",
        "tweed": "a close-up showing tweed fabric texture",
        "chiffon": "a close-up showing chiffon fabric texture",
        "mesh": "a close-up showing mesh fabric texture",
        "corduroy": "a close-up showing corduroy fabric texture",
    },
    "silhouette": {
        "oversized": "an oversized loose garment silhouette",
        "fitted": "a fitted body-hugging garment silhouette",
        "cropped": "a cropped short garment silhouette",
        "longline": "a longline elongated garment silhouette",
        "maxi": "a maxi length garment silhouette",
        "midi": "a midi length garment silhouette",
        "mini": "a mini length garment silhouette",
        "a_line": "an A-line garment silhouette",
        "wide_leg": "a wide-leg trouser silhouette",
        "straight_leg": "a straight-leg trouser silhouette",
        "bootcut": "a bootcut trouser silhouette",
        "flared": "a flared garment silhouette",
        "slim": "a slim-fit garment silhouette",
        "relaxed": "a relaxed-fit garment silhouette",
        "boxy": "a boxy garment silhouette",
        "high_waisted": "a high-waisted garment silhouette",
        "low_rise": "a low-rise garment silhouette",
        "tailored": "a tailored structured garment silhouette",
        "wrap": "a wrap-front garment silhouette",
        "double_breasted": "a double-breasted coat silhouette",
        "structured": "a structured garment silhouette",
        "loose": "a loose-fit garment silhouette",
    },
    "pattern": {
        "stripe": "a garment with a striped pattern",
        "plaid": "a garment with a plaid or tartan pattern",
        "floral": "a garment with a floral pattern",
        "animal": "a garment with an animal print pattern",
        "polka_dot": "a garment with a polka dot pattern",
        "paisley": "a garment with a paisley pattern",
        "geometric": "a garment with a geometric pattern",
        "argyle": "a garment with an argyle pattern",
        "houndstooth": "a garment with a houndstooth pattern",
        "tie_dye": "a garment with a tie-dye pattern",
        "graphic": "a garment with a graphic or logo print",
        "solid": "a garment with a solid plain color",
    },
    "style": {
        "70s": "a garment with a 1970s vintage fashion aesthetic",
        "80s": "a garment with an 1980s vintage fashion aesthetic",
        "90s": "a garment with a 1990s vintage fashion aesthetic",
        "y2k": "a garment with a Y2K fashion aesthetic",
        "goth": "a garment with a gothic fashion aesthetic",
        "boho": "a garment with a bohemian fashion aesthetic",
        "grunge": "a garment with a grunge fashion aesthetic",
        "punk": "a garment with a punk fashion aesthetic",
        "romantic": "a garment with a romantic fashion aesthetic",
        "coquette": "a garment with a coquette fashion aesthetic",
        "western": "a garment with a western fashion aesthetic",
        "preppy": "a garment with a preppy fashion aesthetic",
        "mod": "a garment with a mod fashion aesthetic",
        "minimalist": "a garment with a minimalist fashion aesthetic",
    },
}


def attribute_prompt_catalog():
    """Return stable (dimension, label, prompt) tuples for CLIP text encoding."""
    rows = [("category", label, prompt) for label, prompt in _CATEGORY_PROMPTS.items()]
    for dimension, values in _GROUPS.items():
        rows.extend((dimension, label, prompt) for label, prompt in values.items())
    return rows


def predict_visual_attributes(image_vectors, text_vectors, catalog=None,
                              min_score=0.19, second_label_margin=0.025):
    """Infer image attributes from CLIP image/text similarity; omit weak guesses.

    The returned labels are image-derived, not seller metadata. Two labels are
    retained only when their scores are close, allowing multi-color/pattern items.
    """
    catalog = catalog or attribute_prompt_catalog()
    images = np.asarray(image_vectors, dtype=np.float32)
    texts = np.asarray(text_vectors, dtype=np.float32)
    if images.ndim == 1:
        images = images.reshape(1, -1)
    if texts.ndim != 2 or images.ndim != 2 or images.shape[1] != texts.shape[1]:
        raise ValueError("Image and text embedding dimensions must agree")
    if texts.shape[0] != len(catalog):
        raise ValueError("Prompt catalog length must match text embeddings")
    similarities = images @ texts.T
    output = []
    for row in similarities:
        groups = {}
        for index, (dimension, label, _) in enumerate(catalog):
            groups.setdefault(dimension, []).append((label, float(row[index])))
        attributes = {}
        confidence = {}
        for dimension, values in groups.items():
            ranked = sorted(values, key=lambda item: item[1], reverse=True)
            minimum = max(min_score, 0.22) if dimension == "category" else min_score
            if not ranked or ranked[0][1] < minimum:
                continue
            selected = [ranked[0][0]]
            if (dimension != "category" and len(ranked) > 1
                    and ranked[1][1] >= minimum
                    and ranked[0][1] - ranked[1][1] <= second_label_margin):
                selected.append(ranked[1][0])
            attributes[dimension] = selected
            confidence[dimension] = round(ranked[0][1], 4)
        attributes["confidence"] = confidence
        output.append(attributes)
    return output
