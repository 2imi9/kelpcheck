#!/usr/bin/env python
"""Put Studio's fine-tuned Tiny weights into an rslearn checkpoint of the same architecture (model_tiny.yaml).

Studio's download holds a Lightning checkpoint (state_dict only, written by Studio's runner on an older rslearn).
We take a checkpoint our own pipeline wrote for model_tiny.yaml as the template, swap in Studio's state_dict, and
save it. Exits 1 unless every key and every tensor shape matches, so a partial load can never pass silently.
With it, `rslearn model test/predict` runs Studio's exact model in our pipeline: same weights, no pixel filter.
"""
import argparse
import sys

import torch

ap = argparse.ArgumentParser()
ap.add_argument("--template", required=True, help="a .ckpt our pipeline wrote for model_tiny.yaml (trusted)")
ap.add_argument("--studio", required=True, help="Studio's checkpoint.ckpt")
ap.add_argument("--out", required=True)
a = ap.parse_args()

# Studio's file came from a download: load tensors only (its pickle holds just OrderedDict and tensor storages).
studio = torch.load(a.studio, map_location="cpu", weights_only=True)
template = torch.load(a.template, map_location="cpu", weights_only=False)
s, t = studio["state_dict"], template["state_dict"]
missing, unexpected = sorted(set(t) - set(s)), sorted(set(s) - set(t))
shapes = [k for k in set(s) & set(t) if s[k].shape != t[k].shape]
print(f"Studio keys {len(s)}, template keys {len(t)}; missing {len(missing)}, unexpected {len(unexpected)}, "
      f"shape mismatches {len(shapes)}")
for name, ks in (("missing", missing), ("unexpected", unexpected), ("shape", sorted(shapes))):
    for k in ks[:15]:
        print(f"  {name}: {k} {tuple(s[k].shape) if k in s else ''} {tuple(t[k].shape) if k in t else ''}")
if missing or unexpected or shapes:
    sys.exit(1)
template["state_dict"] = {k: s[k].to(t[k].dtype) for k in t}
template.pop("optimizer_states", None)
template.pop("lr_schedulers", None)
torch.save(template, a.out)
print("wrote", a.out)
