"""Plant batch (Jason 12-17: "not enough variation, especially with some of the plants"). One clump per picture on
pure white, full plant with its base on the ground line, so it cuts clean and stands on a slot. Colour variety comes
from the page (hue shifts, drifts, mirror, size), so one drawing per kind x 2 is enough."""
import json
WHITE = ("isolated on pure white background, single plant clump centered, full plant from soil to top in frame, "
         "clean sharp outline, studio product photo, photo of ")
NEG = "pot, vase, scenery, background, grass lawn, sky, horizon, cropped, cut off, text, watermark, cartoon, illustration, blurry"
P = {"coneflower": "a clump of purple coneflowers", "black-eyed-susan": "a clump of black-eyed Susan flowers", "salvia": "a clump of blue salvia",
 "daylily": "a clump of orange daylilies", "iris": "a clump of purple bearded iris", "tulips": "a clump of red tulips", "daffodils": "a clump of yellow daffodils",
 "fern": "a lush green fern clump", "hellebore": "a hellebore plant with pink flowers", "azalea": "a small pink azalea shrub",
 "rhododendron": "a rhododendron shrub with purple flowers", "spirea": "a round spirea shrub with pink flowers", "holly": "a holly shrub with red berries",
 "juniper": "a spreading juniper shrub", "yucca": "a yucca plant", "prickly-pear": "a prickly pear cactus with pads", "barrel-cactus": "a golden barrel cactus",
 "ocotillo": "an ocotillo plant with red tips", "ca-poppy": "a clump of orange California poppies", "sage": "a silver sage shrub", "rosemary": "a rosemary shrub",
 "tomato-cage": "a tomato plant in a wire tomato cage with red tomatoes", "pepper-plant": "a pepper plant with red peppers", "pumpkins": "a pumpkin vine with orange pumpkins",
 "mums": "a mound of orange chrysanthemums", "kale": "an ornamental purple kale", "winterberry": "a winterberry shrub with red berries, no leaves",
 "red-dogwood": "a red twig dogwood shrub in winter", "zinnias": "a clump of colourful zinnias", "marigolds": "a clump of orange marigolds",
 "foxglove": "tall pink foxglove flowers", "hollyhock": "tall pink hollyhocks", "boxwood-ball": "a round clipped boxwood shrub", "hydrangea-blue": "a blue mophead hydrangea shrub",
 "peony-white": "a white peony plant in bloom", "bleeding-heart": "a bleeding heart plant", "lupine": "purple and pink lupines", "aster": "a clump of purple asters",
 "sedum": "an autumn joy sedum clump", "blue-fescue": "a blue fescue grass clump"}
jobs = [{"out": f"plants/plant2-{n}~{k}.webp", "prompt": WHITE + d, "negative": NEG, "width": 1024, "height": 1024,
         "out_max": 1024, "seed": 91000 + 113 * k} for n, d in P.items() for k in range(2)]
json.dump(jobs, open("plant-jobs.json", "w"), indent=1); print(len(jobs))
