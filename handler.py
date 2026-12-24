"""RunPod Serverless batch handler for GigaCheck-Classifier-Multi (4-bit NF4).

Accepts either:
  - Batch mode: {"input": {"jobs": [{"job_id": "...", "windows": [["uid", "text"], ...]}]}}
  - Single mode: {"input": {"job_id": "...", "windows": [["uid", "text"], ...]}}

Loads the model once per cold start and processes all queued documents sequentially
to amortize cold-start billing across the entire batch.
"""

import os
import time
import torch
import runpod
from transformers import AutoConfig, AutoTokenizer, BitsAndBytesConfig
from gigacheck.model.mistral_ai_detector import MistralAIDetectorForSequenceClassification

MODEL_ID = os.environ.get("GIGACHECK_MODEL_ID", "iitolstykh/GigaCheck-Classifier-Multi")
MAX_LEN = int(os.environ.get("GIGACHECK_MAX_LEN", "1024")) - 2

_TOK = None
_MDL = None
_BOS = None
_EOS = None


def _load_model():
    global _TOK, _MDL, _BOS, _EOS
    if _MDL is not None:
        return
    t0 = time.time()
    cfg = AutoConfig.from_pretrained(MODEL_ID)
    bnb = BitsAndBytesConfig(
        load_in_4bit=True,
        bnb_4bit_compute_dtype=torch.bfloat16,
        bnb_4bit_quant_type="nf4",
    )
    tok = AutoTokenizer.from_pretrained(MODEL_ID)
    if tok.pad_token is None:
        tok.pad_token = tok.unk_token if tok.unk_token is not None else tok.eos_token
    mdl = MistralAIDetectorForSequenceClassification.from_pretrained(
        MODEL_ID,
        quantization_config=bnb,
        device_map="auto",
        with_detr=False,
        num_labels=cfg.num_labels,
    )
    mdl.eval()
    mdl.config.pad_token_id = tok.pad_token_id
    _TOK = tok
    _MDL = mdl
    _BOS = tok.bos_token_id
    _EOS = tok.eos_token_id
    print(f"[gigacheck] loaded {MODEL_ID} in {time.time() - t0:.1f}s", flush=True)


def _score_text(text: str) -> float:
    enc = _TOK(text, add_special_tokens=False)
    tok_ids = enc["input_ids"][:MAX_LEN]
    if not tok_ids:
        return 0.0
    input_ids = torch.tensor([[_BOS] + tok_ids + [_EOS]], device=_MDL.device)
    attention_mask = torch.ones_like(input_ids)
    with torch.no_grad():
        out = _MDL(input_ids=input_ids, attention_mask=attention_mask, return_dict=True)
        logits = out.logits[0].float()
        probs = torch.softmax(logits, dim=-1)
    # In GigaCheck-Classifier-Multi, id2label: 0=ai, 1=human (verify config.id2label if custom)
    ai_idx = 0
    if hasattr(_MDL.config, "id2label") and isinstance(_MDL.config.id2label, dict):
        for k, v in _MDL.config.id2label.items():
            if "ai" in str(v).lower():
                ai_idx = int(k)
                break
    return round(float(probs[ai_idx].item()), 6)


def handler(event):
    _load_model()
    payload = event.get("input") or {}
    jobs = payload.get("jobs")
    if jobs is None:
        jobs = [{
            "job_id": payload.get("job_id", "single"),
            "windows": payload.get("windows", []),
        }]

    t0 = time.time()
    results = []
    total_windows = 0
    for job in jobs:
        jid = job.get("job_id", "unknown")
        windows = job.get("windows", [])
        scores = []
        jt0 = time.time()
        for uid, text in windows:
            scores.append({"uid": uid, "score": _score_text(text)})
            total_windows += 1
        results.append({
            "job_id": jid,
            "scores": scores,
            "sec": round(time.time() - jt0, 3),
        })

    return {
        "model": MODEL_ID,
        "total_jobs": len(results),
        "total_windows": total_windows,
        "total_sec": round(time.time() - t0, 3),
        "results": results,
    }


runpod.serverless.start({"handler": handler})
