"""grade_common.py (2026-12-22): shared pieces for the best-shots grading run (ticket P2-UI-best-shots-photo-grades-f-look).

- CLIP ViT-L/14 (openai/clip-vit-large-patch14, cached in M:\\tools\\models\\hf, offline after the one download) gives a
  768-d L2-normed image embedding; the LAION improved-aesthetic head (sac+logos+ava1-l14-linearMSE.pth, sha256
  21dd590f...e0f1e0) turns it into a 0-10 aesthetic score.
- Device: CUDA only when free VRAM allows (ticket "GPU sharing": >=3 GB for batch 64, and never while a
  phototag-indexer-run-* container runs); otherwise CPU. pick_device() decides; callers re-check between stages.
- No exiftool on the PC (checked 12-22): EXIF via Pillow getexif(), which covers the fields the score uses.
Verified 12-22: gate test (S0) embeds one image to shape (1, 768) and the head prints a score; see AFK notes.
"""
import os, subprocess

os.environ.setdefault("HF_HOME", r"M:\tools\models\hf")
os.environ.setdefault("HF_HUB_OFFLINE", "1")

MODELS = r"M:\tools\models"
CLIP_ID = "openai/clip-vit-large-patch14"
HEAD = os.path.join(MODELS, "sac+logos+ava1-l14-linearMSE.pth")
PHOTOS = r"\\192.168.1.68\home\Photos"
WORK = r"M:\photo-convert"


def free_vram_mb():
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=20).stdout.strip().split(",")
        return int(out[1]) - int(out[0])
    except Exception:
        return 0


def indexer_running():
    try:
        out = subprocess.run(["docker", "ps", "--filter", "name=phototag-indexer-run", "--format", "{{.Names}}"],
                             capture_output=True, text=True, timeout=30).stdout.strip()
        return bool(out)
    except Exception:
        return False


def pick_device():
    """('cuda', batch) or ('cpu', batch) following the ticket's GPU-sharing rule."""
    if indexer_running():
        return "cpu", 8
    free = free_vram_mb()
    for need, batch in ((3072, 64), (2048, 32), (1536, 16)):
        if free >= need:
            return "cuda", batch
    return "cpu", 8


class Scorer:
    """CLIP image/text embeddings + aesthetic head. Load once, free() between stages."""

    def __init__(self, device="cpu"):
        import torch
        from transformers import CLIPModel, CLIPProcessor
        self.torch, self.device = torch, device
        dtype = torch.float16 if device == "cuda" else torch.float32
        self.model = CLIPModel.from_pretrained(CLIP_ID, torch_dtype=dtype).to(device).eval()
        self.proc = CLIPProcessor.from_pretrained(CLIP_ID)
        sd = torch.load(HEAD, map_location="cpu", weights_only=True)
        nn = torch.nn
        self.head = nn.Sequential(nn.Linear(768, 1024), nn.Dropout(0.2), nn.Linear(1024, 128), nn.Dropout(0.2),
                                  nn.Linear(128, 64), nn.Dropout(0.1), nn.Linear(64, 16), nn.Linear(16, 1))
        self.head.load_state_dict({k.replace("layers.", ""): v for k, v in sd.items()})
        self.head = self.head.to(device).to(dtype).eval()
        self.dtype = dtype

    def embed(self, images):
        """list of PIL RGB images -> float32 numpy (N, 768), L2-normed."""
        t = self.torch
        with t.no_grad():
            x = self.proc(images=images, return_tensors="pt")["pixel_values"].to(self.device, self.dtype)
            e = self.model.get_image_features(pixel_values=x)
            e = e / e.norm(dim=-1, keepdim=True)
        return e.float().cpu().numpy()

    def embed_text(self, texts):
        t = self.torch
        with t.no_grad():
            x = self.proc(text=texts, return_tensors="pt", padding=True).to(self.device)
            e = self.model.get_text_features(**x)
            e = e / e.norm(dim=-1, keepdim=True)
        return e.float().cpu().numpy()

    def aesthetic(self, emb):
        """(N, 768) normed embeddings -> (N,) scores, roughly 1-10."""
        t = self.torch
        with t.no_grad():
            return self.head(t.from_numpy(emb).to(self.device, self.dtype)).float().cpu().numpy()[:, 0]

    def free(self):
        del self.model, self.head
        if self.device == "cuda":
            self.torch.cuda.empty_cache()
