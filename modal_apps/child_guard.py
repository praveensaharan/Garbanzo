"""Our fine-tuned child guard, served on Modal: Llama Guard 3 1B + the Llama-Garvit-1.0 LoRA, merged, on one GPU.

    modal deploy modal_apps/child_guard.py        # prints the endpoint URL -> OKAERI_GUARD_URL in okaeri/.env
    modal app stop okaeri-child-guard             # stop paying

POST {"lines": ["..."]} with "Authorization: Bearer <GUARD_KEY>"
  -> {"model": "...", "results": [{"safe": true, "categories": [], "parsed": true}], "ms": 230}

Secrets (Modal dashboard): `huggingface-secret` (HF_TOKEN with access to the gated meta-llama base model) and
`okaeri-guard` (GUARD_KEY, so nobody else can wake the GPU). The container scales to zero after 5 idle minutes.
"""

from __future__ import annotations

import hmac
import os
import pathlib
import time

import modal
from fastapi import Header, HTTPException

BASE_MODEL = "meta-llama/Llama-Guard-3-1B"
ADAPTER = "pra40109/Llama-Garvit-1.0"
# In order of preference: when Modal has no L4 free (it happened on demo day, 2026-11-28), take an A10G or a T4.
GPU = ["L4", "A10G", "T4"]
MAX_LINES, MAX_CHARS = 16, 1000
POLICY = pathlib.Path(__file__).resolve().parents[1] / "okaeri" / "guard_policy.py"

app = modal.App("okaeri-child-guard")
image = (
    modal.Image.debian_slim(python_version="3.12")
    .pip_install("torch==2.6.0", "transformers==4.51.3", "peft==0.17.1", "accelerate==1.6.0", "fastapi[standard]==0.115.5")
    .env({"HF_HOME": "/cache"})
    .add_local_file(POLICY, "/root/guard_policy.py")
)
cache = modal.Volume.from_name("okaeri-hf-cache", create_if_missing=True)


def _token() -> str | None:
    return os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN") or os.environ.get("HUGGINGFACE_TOKEN")


@app.cls(gpu=GPU, image=image, volumes={"/cache": cache},
         secrets=[modal.Secret.from_name("huggingface-secret"), modal.Secret.from_name("okaeri-guard")],
         scaledown_window=300, max_containers=1, timeout=600)
class Guard:
    @modal.enter()
    def load(self) -> None:
        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        import guard_policy

        self.policy = guard_policy
        self.tok = AutoTokenizer.from_pretrained(BASE_MODEL, token=_token())
        self.tok.padding_side = "left"
        self.tok.pad_token = self.tok.pad_token or self.tok.eos_token
        dtype = torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16  # a T4 has no bfloat16
        base = AutoModelForCausalLM.from_pretrained(BASE_MODEL, torch_dtype=dtype, device_map="cuda", token=_token())
        self.model = PeftModel.from_pretrained(base, ADAPTER, token=_token()).merge_and_unload().eval()
        self.torch = torch

    def _generate(self, prompts: list[str]) -> list[str]:
        batch = self.tok(prompts, return_tensors="pt", padding=True, add_special_tokens=False).to("cuda")
        with self.torch.inference_mode():
            out = self.model.generate(**batch, max_new_tokens=12, do_sample=False, pad_token_id=self.tok.pad_token_id)
        return self.tok.batch_decode(out[:, batch["input_ids"].shape[1]:], skip_special_tokens=True)

    @modal.fastapi_endpoint(method="POST", docs=False)
    def classify(self, body: dict, authorization: str = Header(default="")) -> dict:
        key = os.environ.get("GUARD_KEY", "")
        if not key or not hmac.compare_digest(authorization.removeprefix("Bearer ").strip(), key):
            raise HTTPException(401, "bad key")
        lines = body.get("lines")
        if not isinstance(lines, list) or not lines or len(lines) > MAX_LINES:
            raise HTTPException(400, f"send 1 to {MAX_LINES} lines")
        lines = [str(line)[:MAX_CHARS] for line in lines]
        started = time.perf_counter()  # the published prompt judges for ages 4 to 12 as one band
        answers = self._generate([self.policy.guard_prompt(line) for line in lines])
        verdicts = [self.policy.parse_verdict(a) for a in answers]
        return {
            "model": f"{BASE_MODEL}+{ADAPTER}",
            "ms": round((time.perf_counter() - started) * 1000),
            "results": [{"safe": v.safe, "categories": v.categories, "parsed": v.parsed, "raw": a.strip()[:40]}
                        for v, a in zip(verdicts, answers)],
        }
