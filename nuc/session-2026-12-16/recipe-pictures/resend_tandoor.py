"""Put the kept recipes back into Tandoor (Jason, 2026-12-16: "plan resending the 249 items").

WHY. Tandoor's database was started fresh on 2026-09-04 and holds one recipe, but
Kitchen still has every recipe anyone kept, each with a tandoor_id that now points
at nothing. This sends each of those again, the same way Keep does, and re-attaches
what Kitchen holds on disk: the hero photo, the source page's step photos, your own
step photos and the drawn step pictures. Nutrition is pushed as on Keep.

WHAT STAYS. kept_by and kept_at are left as they were (only tandoor_id changes), so
"who kept it, and when" survives. A recipe whose tandoor_id still exists is skipped.

    python resend_tandoor.py --show          count only, writes nothing
    python resend_tandoor.py --one           the oldest missing recipe, then stop
    python resend_tandoor.py --all           every missing recipe
    python resend_tandoor.py --finish 4 6    only the photos/drawings/nutrition step, by Tandoor id

Run inside the kitchen container:  docker exec kitchen python resend_tandoor.py --show
"""
import asyncio
import sys

from app import importer, store, tandoor
from app.main import _photo_url, _push_own_photo_tandoor, _reattach_step_files


async def _exists(tandoor_id: str) -> bool:
    if not (tandoor_id or "").isdigit():
        return False
    try:
        await tandoor._call("GET", f"/api/recipe/{tandoor_id}/")
        return True
    except tandoor.TandoorError as e:
        if "(404)" in str(e):
            return False
        raise


async def missing() -> list:
    with store._db() as conn:
        rows = conn.execute(
            "SELECT id, title, tandoor_id FROM drafts WHERE tandoor_id != '' "
            "ORDER BY created").fetchall()
    out = []
    for row in rows:
        d = {"id": row["id"], "title": row["title"], "tandoor_id": row["tandoor_id"]}
        if not await _exists(d["tandoor_id"]):
            out.append(d)
    return out


async def resend(draft: dict) -> str:
    draft_id = draft["id"]
    full = store.get(draft_id)
    recipe = full["recipe"]
    new_id = await tandoor.keep(recipe, draft_id)
    with store._db() as conn:
        conn.execute("UPDATE drafts SET tandoor_id=? WHERE id=?", (str(new_id), draft_id))
    await finish(draft_id, recipe, new_id)
    return str(new_id)


async def finish(draft_id: str, recipe: dict, new_id) -> None:
    """Everything after the recipe itself: photos, drawings, nutrition."""
    await _push_own_photo_tandoor(draft_id, recipe, new_id)
    for step in importer.attach_images(recipe.get("steps", []), recipe.get("images", [])):
        url, alt = _photo_url(step.get("photo"))
        if url:
            await tandoor.push_step_photo(new_id, step["n"], url, alt)
    await _reattach_step_files(draft_id, recipe, new_id)
    await tandoor.push_recipe_nutrition(new_id)


async def finish_ids(ids: list) -> int:
    """--finish: re-run only the after-step for recipes already re-sent."""
    for tid in ids:
        d = store.get_by_tandoor_id(tid)
        if not d:
            print(f"  no Kitchen draft for Tandoor {tid}")
            continue
        await finish(d["id"], d["recipe"], tid)
        print(f"  finished {d['title']!r} ({tid})", flush=True)
    return 0


async def main(arg: str) -> int:
    todo = await missing()
    print(f"kept in Kitchen but missing from Tandoor: {len(todo)}")
    if arg == "--show":
        return 0
    if arg == "--one":
        todo = todo[:1]
    ok = bad = 0
    for d in todo:
        try:
            new_id = await resend(d)
            ok += 1
            print(f"  ok   {d['title']!r}: {d.get('tandoor_id')} -> {new_id}", flush=True)
        except Exception as e:     # one bad recipe must not stop the rest
            bad += 1
            print(f"  FAIL {d['title']!r}: {type(e).__name__}: {str(e)[:200]}", flush=True)
    print(f"done: {ok} sent, {bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--finish":
        sys.exit(asyncio.run(finish_ids(sys.argv[2:])))
    if len(sys.argv) != 2 or sys.argv[1] not in ("--show", "--one", "--all"):
        print(__doc__)
        sys.exit(2)
    sys.exit(asyncio.run(main(sys.argv[1])))
