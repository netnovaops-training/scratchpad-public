"""Japan set (Jason 12-17): backgrounds plus garden items and buildings, same rules as plates v2 (straight lens, no beds
baked in, key words first for CLIP's ~77 tokens). Pin-only region like british until Jason says who gets it."""
import json
LENS = "photo, 50mm lens at eye level, straight level horizon, one-point perspective"
PLACE = "a Japanese garden lawn with mossy stones and clipped pines, a wooden temple roof and green hills far behind"
SEA = {"spring": "spring, pink cherry blossoms", "summer": "summer, lush green moss and leaves",
       "autumn": "autumn, red Japanese maples", "winter": "winter, snow on pines and ground"}
TIME = {"morning": "soft clear morning sky, gentle early light", "day": "bright blue sky with small white clouds",
        "evening": "golden sunset sky", "night": "dark blue night sky with moonlight", "wet": "grey rainy overcast sky, wet ground"}
NEG = ("fisheye, wide-angle distortion, panorama, curved horizon, tilted horizon, low angle, garden beds, raised beds, "
       "people, cars, text, watermark, cartoon, illustration, painting, anime, blurry, lowres")
jobs = [{"out": f"plates2/japan-{s}-{t}~{k}.webp",
         "prompt": f"{LENS}, {PLACE}, {SEA[s]}, {TIME[t]}, open empty lawn in the foreground, natural light, realistic",
         "negative": NEG, "width": 1344, "height": 768, "out_max": 1600, "seed": 31000 + 53 * k}
        for s in SEA for t in TIME for k in range(2)]
WHITE = "isolated on pure white background, single object small and centered, long shot, photo of "
ADD = {
 "beds-japan": "a neat low bed of moss, azaleas and round stones with a small Japanese maple",
 "jp-torii": "a red Japanese torii gate", "jp-stone-lantern": "a grey stone Japanese garden lantern",
 "jp-pagoda": "a small five-storey wooden Japanese pagoda", "jp-tea-house": "a small wooden Japanese tea house with a tiled roof",
 "jp-minka": "a traditional Japanese farmhouse with a thatched roof", "jp-bridge": "a red arched wooden Japanese garden bridge",
 "jp-water-basin": "a stone tsukubai water basin with a bamboo spout", "jp-deer-scarer": "a bamboo shishi-odoshi water fountain",
 "jp-bonsai": "a bonsai pine tree in a shallow ceramic pot", "jp-maple-pot": "a red Japanese maple tree in a glazed pot",
 "jp-bamboo-fence": "a short section of woven bamboo garden fence", "jp-koi": "two orange and white koi fish",
 "jp-crane": "a red-crowned crane bird standing", "jp-lantern-paper": "a red paper chochin lantern hanging",
 "jp-stepping-stones": "a short path of flat round stepping stones in moss", "jp-cat": "a white lucky cat maneki-neko figurine",
}
for n, d in ADD.items():
    for k in range(2):
        jobs.append({"out": f"addons/{n}~{k}.webp", "prompt": WHITE + d,
                     "negative": "scenery, landscape, background, grass field, sky, horizon, cropped, cut off, text, watermark, cartoon, illustration",
                     "width": 1024, "height": 1024, "out_max": 1024, "seed": 57000 + 89 * k})
json.dump(jobs, open("japan-jobs.json", "w"), indent=1)
print(len(jobs))
