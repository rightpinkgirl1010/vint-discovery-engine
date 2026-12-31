"""Sort unlabeled outfit pins into categories with the CLIP model the matcher already loads."""

# (prompt, board section, words that tell the matcher the item type)
KINDS = [
    ("a product photo of a handbag or purse", "Bags Baby", "handbag"),
    ("a photo of shoes, boots or sandals", "Twinkle Toes", "shoe"),
    ("a photo of a top, shirt or blouse", "On Top", "top shirt"),
    ("a photo of a jacket or coat", "On Top", "jacket"),
    ("a photo of pants, jeans or shorts", "Bottom Bitches", "pants"),
    ("a photo of a skirt", "Bottom Bitches", "skirt"),
    ("a photo of a dress", "Dresses", "dress"),
    ("a close up photo of jewelry", "Jewelry", "jewelry"),
    ("a person wearing a full outfit", "Full outfits", ""),
]


def apply(model, pins, known, util):
    """Label pins that have no section. Returns {src: kind index} for every unlabeled pin."""
    known = dict(known or {})
    loose = [p for p in pins if not p.get("section")]
    todo = [p for p in loose if p["src"] not in known]
    if todo:
        text = model.encode([k[0] for k in KINDS], convert_to_tensor=True)
        images = model.encode([p["img"] for p in todo], batch_size=32, convert_to_tensor=True)
        for pin, best in zip(todo, util.cos_sim(images, text).argmax(dim=1).tolist()):
            known[pin["src"]] = int(best)
    result = {}
    for pin in loose:
        _, section, words = KINDS[known[pin["src"]]]
        result[pin["src"]] = known[pin["src"]]
        pin["section"] = section
        if words:
            pin["title"] = f"{words} {pin.get('title', '')}"
    return result
