"""Record the NSFW review page's DEFAULT choices (score >= 0.8 = yes, else no) for every item,
when Jason approves the page as shown without saving pages ("the nsfw looks good, move it", 2026-12-21).
Appends to M:\\photo-convert\\nsfw-review.csv via nsfw_review.save_choices (same format as the page)."""
import nsfw_review as r
items = r.ITEMS
ticked = {i["sha256"] for i in items if i["score"] >= r.HIGH}
r.save_choices(items, ticked)
print(len(items), "items,", len(ticked), "yes")
