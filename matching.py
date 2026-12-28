"""Rank listing photographs against every saved visual reference."""


def rank_pin_matches(scores, pins, limit=5, threshold=0.74):
    if limit <= 0:
        return []
    ranked = sorted(
        ((float(score), index) for index, score in enumerate(scores) if index < len(pins)),
        key=lambda pair: (-pair[0], pair[1]),
    )
    matches = []
    for score, index in ranked:
        if score < threshold:
            break
        pin = pins[index]
        matches.append({
            "src": pin["src"],
            "url": pin.get("url", ""),
            "board": pin.get("board", "Pinterest"),
            "sim": round(score, 3),
        })
        if len(matches) >= limit:
            break
    return matches
