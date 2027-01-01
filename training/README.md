# Training your own StoryForge writer model

Goal: fine-tune Qwen3-32B (Apache 2.0) with QLoRA so romance intensity
is controllable inside normal fiction, then serve it yourself.
Compute is the cheap part; edited data is the real investment.

## 1. Rent a GPU (training)

- RunPod (runpod.io) -> Pods -> Deploy -> 1x H100 80GB
  (~$2.69-4.39/hr) or A100 80GB for a first small run.
- Template: RunPod PyTorch. Volume disk: 100 GB (weights + data).
- Add your SSH key in RunPod settings before deploying.

## 2. Set up (on the pod)

```bash
git clone https://github.com/Qizhaolouis/storyforge
pip install llamafactory   # or: pip install -e ".[torch,metrics]" from its repo
```

## 3. Data

Format: JSONL, one scene per line, ShareGPT style. See
`dataset.example.jsonl`. Rules that matter:

- 5,000-20,000 scenes, each 600-1,500 Chinese characters.
- Tag every scene with its intensity band in the instruction
  (e.g. `[intensity=70]`) so the dial is learnable.
- All romantic characters are adults; consent is clear.
- Only use text you wrote, licensed, or generated and then edited.
  Do not scrape copyrighted novels.
- Hold out 5% as validation; never train on your test prompts.

## 4. Train (QLoRA)

```bash
llamafactory-cli train training/qwen3-32b-qlora.yaml
```

Rough cost: 10k scenes (~20M tokens) is a few H100-hours,
about $10-30 of compute. Watch validation loss; stop when it rises.

## 5. Evaluate before serving

Generate 20 fixed test prompts at intensity 30/60/85 and check:
band control, repetition rate (storyforge.repetition), character
consistency, refusal rate. Compare against the base model blind.

## 6. Serve

- Merge adapter or load LoRA in vLLM:
  `vllm serve Qwen/Qwen3-32B --enable-lora --lora-modules storyforge=./adapter`
- Point StoryForge at it (OpenAI-compatible):
  `STORYFORGE_BASE_URL=http://localhost:8000/v1 STORYFORGE_MODEL=storyforge`
- Production: RunPod Serverless endpoint (scale to zero, per-second
  billing) instead of an always-on pod.

## 7. Keep the boundary

Self-hosting removes the API provider's content policy, not the law:
adults only, clear consent, age gate in the product, and payment/host
terms still apply if this ever becomes public.
