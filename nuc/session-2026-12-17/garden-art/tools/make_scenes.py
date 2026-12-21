"""Write scene-jobs-full.json: whole pre-rendered header/page backgrounds, 4 regions x 4 seasons x 5 sky moods (80).
Jason 12-17: "That would be ok to have a pre rendered background instead"; compress after (compress_scenes.py)."""
import json
NEG = ("cartoon, illustration, painting, drawing, text, watermark, logo, people, person, power lines, blurry, lowres, "
       "oversaturated, house, building, roof, windows, shed, cars, street, close-up")
CITY = {"east": "New York", "north": "Chicago", "south": "Phoenix", "west": "Los Angeles"}
PLANTS = {
 ("east", "spring"): "a flowering dogwood and young maples, tulip and daffodil beds, a cedar raised bed with seedlings",
 ("east", "summer"): "full green maples, hydrangeas, black-eyed susans and a vegetable raised bed",
 ("east", "autumn"): "orange and red sugar maples, chrysanthemums, asters and a few pumpkins",
 ("east", "winter"): "evergreens and bare deciduous trees, holly with red berries, dormant raised beds",
 ("north", "spring"): "flowering crabapple and lilac, tulips, daffodils and creeping phlox",
 ("north", "summer"): "green oaks and maples, peonies, coneflowers and daylilies",
 ("north", "autumn"): "golden and red maples, mums, sedum and ornamental grasses",
 ("north", "winter"): "spruce and pine, bare birches, red-twig dogwood, snow-covered beds",
 ("south", "spring"): "palo verde trees in yellow bloom, agave, barrel cactus and desert marigold on gravel",
 ("south", "summer"): "mesquite trees, saguaro, red bird of paradise and lantana on gravel",
 ("south", "autumn"): "mesquite and olive trees, agave, desert milkweed and purple sage on gravel",
 ("south", "winter"): "olive and mesquite trees, aloe in orange bloom, golden barrel cactus on gravel",
 ("west", "spring"): "jacaranda in purple bloom, a fan palm, california poppies and lavender",
 ("west", "summer"): "olive trees and palms, lavender, salvia and bougainvillea",
 ("west", "autumn"): "olive trees, a fan palm, ornamental grasses and orange marigolds",
 ("west", "winter"): "citrus trees with oranges, a fan palm, aloe and succulents in bloom",
}
SKY = {
 "morning": "soft clear morning sky with small white clouds, gentle early light",
 "day": "bright blue sky with big white cumulus clouds",
 "evening": "warm golden sunset sky with glowing peach clouds",
 "night": "calm deep blue night sky with a moon and stars, garden softly lit by moonlight and small path lights",
 "wet": "soft grey overcast sky with light rain, wet leaves",
}
jobs = []
for (r, s), plants in PLANTS.items():
    for k, sky in SKY.items():
        if k == "wet" and s == "winter" and r in ("east", "north"):
            sky = "pale grey winter sky with gently falling snow, snow on the ground"
        jobs.append({"out": f"scenes/{r}-{s}-{k}.webp",
                     "prompt": f"wide low-angle panoramic photo of a beautiful backyard home garden near {CITY[r]} in {s}, {plants}, "
                               f"trees framing the left and right edges, low garden beds along the bottom, a big open {sky} "
                               f"taking up the top half of the picture, natural light, high detail, realistic",
                     "negative": NEG, "width": 1536, "height": 640, "out_max": 1600, "seed": 20000 + len(jobs)})
json.dump(jobs, open("scene-jobs-full.json", "w"), indent=1); print(len(jobs))
