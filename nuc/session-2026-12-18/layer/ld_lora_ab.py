"""A/B of realism add-ons on top of LayerDiffuse + detail 0.7 (12-18): camera-style prompt, Touch of Realism V2,
Wild nature XL, Photorealistic slider. Same seed per subject. Output /tmp/ldab/<subject>-<combo>.png"""
import sys, os, time
sys.path.insert(0, "/models/layer")
import ld_core
os.makedirs("/tmp/ldab", exist_ok=True)
p = ld_core.load()
L = "/models/loras/"
p.load_lora_weights(L, weight_name="1705430-Touch_of_Realism_SDXL_V2.safetensors", adapter_name="tor")
p.load_lora_weights(L, weight_name="239922-Wild_nature_XL.safetensors", adapter_name="wild")
p.load_lora_weights(L, weight_name="117060-sdxl_photorealistic_slider_v1-0.safetensors", adapter_name="slider")
S = {"maple": ("a single sugar maple tree in summer, the entire tree fully visible from the roots to the very top of the crown, natural shape typical of a sugar maple, photorealistic, natural soft daylight, highly detailed, sharp focus",
               "raw photo of a single sugar maple tree in summer standing alone, the entire tree fully visible from the roots to the very top of the crown, soft overcast natural light, shot on a 70-200mm telephoto lens at f/8 from a distance, true-to-life colour, fine bark and leaf texture", 896, 1344),
     "boulder": ("a large mossy granite boulder resting on the ground, seen from the side at eye level from a few metres away, low angle view across the ground, not from above, one single isolated object with empty space all around it, photorealistic, natural soft daylight, highly detailed, sharp focus",
                 "raw photo of a large mossy granite boulder resting on the ground, one single isolated object with empty space all around it, seen from the side at eye level from a few metres away, soft overcast natural light, shot on a 70-200mm lens at f/8, true-to-life colour, fine lichen and stone texture", 1152, 896)}
C = [("7-base+tor", 0, {"tor": .45}), ("8-base+wild", 0, {"wild": .45}), ("9-base+slider", 0, {"slider": 1.0})]   # round 2: plain prompt keeps transparency
for subj, (pa, pb, w, h) in S.items():
    for tag, which, ad in C:
        names = ["transparent", "detail"] + list(ad); wts = [1.0, ld_core.DETAIL] + list(ad.values())
        p.set_adapters(names, wts)
        pr = ("touch-of-realismV2, " if "tor" in ad else "") + (pa, pb)[which]   # trigger first (77-token limit cut it last time)
        t = time.time(); ld_core.draw(p, pr, 23, w=w, h=h).save(f"/tmp/ldab/{subj}-{tag}.png"); print(subj, tag, round(time.time() - t, 1), flush=True)
