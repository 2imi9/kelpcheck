"""Trains the scoring tool's linear head on five frozen models and saves every test prediction, by
protocols/hand_labels/plan_random_test_sample_models.md. Runs in the scoring tool's own environment (geo-eval-harness,
branch kelp, with data/kelp in its folder). It never scores the test windows: kelp/benchmark_model_score.py does.

    python benchmark_models.py --weights                   download every model's weights, then stop
    python benchmark_models.py --out <dir> [--runs a b]    run them

Output per run and seed: <out>/<run>/seed<k>.json  the settings kept and every validation score
                         <out>/<run>/seed<k>.npz   for both tests: call (1 kelp, 0 none) and p_kelp, in file order
A seed whose .npz exists is skipped, so a stopped job can be started again.
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
from geo_eval_harness.config.presets import resolve_run_config
from geo_eval_harness.config.run import RunConfig
from geo_eval_harness.datasets import get_bench_dataset_class
from geo_eval_harness.main import instantiate_dataset_model
from geo_eval_harness.segmentation_probe import GPUTensorCache
from geo_eval_harness.segmentation_task import build_seg_probe_and_solver
from torch.utils.data import DataLoader

TERRAFM = ("MBZUAI/TerraFM", "TerraFM-B.pth", "86f62795ff0e8dfae729e170e0ed82fb3e07ec9e")
# run: (preset, settings, input size set after the weights are loaded)
RUNS = {
    "oe_tiny_40m": ("olmoearth_v1_2_tiny", {"patch_size": 4}, None),
    "oe_base_40m": ("olmoearth_v1_2_base", {"patch_size": 4}, None),
    "dofa_base_40m": ("torchgeo/dofa_base", {"img_size": 512, "target_size": 512}, None),
    "terrafm_base_40m": ("terrafm/base_s2", {}, 512),  # its weights load only at 224
    "resnet50_40m": ("timm/resnet50", {}, None),
    "oe_tiny_preset": ("olmoearth_v1_2_tiny", {}, None),
    "oe_base_preset": ("olmoearth_v1_2_base", {}, None),
    "dofa_base_preset": ("torchgeo/dofa_base", {}, None),
    "terrafm_base_preset": ("terrafm/base_s2", {}, None),
}
FINEST = {"40m": 32, "oe": 16, "dofa": 14, "terrafm": 14}  # cells along a window's side in the finest feature grid
SEEDS, RATES, EPOCHS, BATCH = (0, 1, 2), (3e-4, 1e-3, 3e-3, 1e-2), 50, 16
TESTS = {"test_same_coast": "kelp-same-coast", "test_new_coasts": "kelp-new-coasts"}


def settings(run, device, epochs, pretrained=True):
    preset, kwargs, _ = RUNS[run]
    kwargs = dict(kwargs)
    if preset.startswith("terrafm"):
        if pretrained:
            from huggingface_hub import hf_hub_download

            repo, name, revision = TERRAFM
            kwargs["checkpoint_path"] = hf_hub_download(repo, name, revision=revision)
        else:
            kwargs["pretrained"] = False
    if preset.startswith("timm") and not pretrained:
        kwargs["pretrained"] = False
    cfg = RunConfig.model_validate({
        "model": {"name": preset, "kwargs": kwargs},
        "datasets": list(TESTS.values()),
        "input": {"bands": "all", "time_steps": 3, "normalization": "dataset", "image_size": None},
        "runtime": {"device": device, "batch_size": BATCH, "workers": 0},
        "segmentation": {"head": "linear", "epochs": epochs, "batch_size": BATCH, "ignore_index": 255,
                         "cache_features": True, "cache_dtype": "float16"},
    })
    return resolve_run_config(cfg, "kelp-new-coasts")


def build(run, device, epochs=EPOCHS, pretrained=True):
    """(settings, frozen model) of one run."""
    cfg, preset = settings(run, device, epochs, pretrained)
    bench = get_bench_dataset_class("kelp-new-coasts")()
    windows = bench.get_dataset("train", time_steps=3)
    model = instantiate_dataset_model(cfg, preset, bench, windows, torch.device(device))
    if RUNS[run][2]:
        model.target_size = RUNS[run][2]
    return cfg, model


def miou(call, mask):
    iou = [((call == k) & (mask == k)).sum() / (((call == k) | (mask == k)) & (mask <= 1)).sum() for k in (0, 1)]
    return float(np.mean(iou))


@torch.no_grad()
def predict(solver, cache):
    """P(kelp) and the calls, (windows, 128, 128), in the cache's order."""
    solver.model.eval()
    logits = torch.cat([x.float().cpu() for x, _ in solver._evaluation_batches(cache, BATCH)])
    return logits.softmax(1)[:, 1].numpy(), logits.argmax(1).numpy().astype(np.uint8)


def features(run, cfg, model, device):
    """Every split's frozen features, made once: no seed or learning rate changes them."""
    probe, _ = build_seg_probe_and_solver(model, 2, cfg.segmentation, torch.device(device))
    out = {}
    for split, (name, part) in {"train": ("kelp-new-coasts", "train"), "val": ("kelp-new-coasts", "val"),
                                **{t: (d, "test") for t, d in TESTS.items()}}.items():
        data = get_bench_dataset_class(name)().get_dataset(part, time_steps=3)
        loader = DataLoader(data, batch_size=cfg.runtime.batch_size, num_workers=cfg.runtime.workers, shuffle=False)
        cache = probe.extract_segmentation_features(loader, cache_dtype=torch.float16)
        out[split] = GPUTensorCache.from_cached(cache, torch.device(device), amp=True)
        grid = max(layer.shape[-1] for layer in cache.layer_tensors)
    want = FINEST["40m" if run.endswith("_40m") else run.split("_")[0]]
    assert grid == want, f"{run}: the finest feature grid is {grid}, not {want}"
    for hook in probe.hooks:
        hook.remove()
    return out


def train(cfg, model, caches, seed, device):
    """The head with the best validation mIoU over the learning rates, and a record of all of them."""
    val_mask = caches["val"].masks.cpu().numpy()
    best, record = None, []
    for rate in RATES:
        torch.manual_seed(seed)
        seg = cfg.segmentation.model_copy(update={"learning_rate": rate})
        probe, solver = build_seg_probe_and_solver(model, 2, seg, torch.device(device))
        score = solver.fit_cached(caches["train"], caches["val"], batch_size=BATCH, epochs=seg.epochs, verbose=False)
        again = miou(predict(solver, caches["val"])[1], val_mask)
        assert abs(again - score) < 1e-4, f"the saved head scores {again} on validation, training said {score}"
        record.append({"learning_rate": rate, "val_miou": score, "epoch": solver.best_epoch})
        if best is None or score > best[0]:
            best = (score, {t: predict(solver, caches[t]) for t in TESTS}, record[-1])
        for hook in probe.hooks:
            hook.remove()
    return best[1], {"kept": best[2], "tried": record}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out")
    ap.add_argument("--weights", action="store_true")
    ap.add_argument("--runs", nargs="+", choices=RUNS, default=list(RUNS))
    ap.add_argument("--device", default="cuda")
    ap.add_argument("--check", action="store_true", help="a short try; TerraFM and ResNet-50 get random weights")
    a = ap.parse_args(argv)
    if a.weights:
        for run in a.runs:
            build(run, "cpu")
            print(f"{run}: weights are here and load")
        return
    seeds, epochs = (SEEDS[:2], 2) if a.check else (SEEDS, EPOCHS)
    for run in a.runs:
        out = Path(a.out) / (f"check_{run}" if a.check else run)  # a try-out never stands in for a run
        todo = [s for s in seeds if not (out / f"seed{s}.npz").exists()]
        if not todo:
            continue
        out.mkdir(parents=True, exist_ok=True)
        start = time.time()
        cfg, model = build(run, a.device, epochs, pretrained=not a.check)
        caches = features(run, cfg, model, a.device)
        print(f"{run}: features of every window in {time.time() - start:.0f} s", flush=True)
        for seed in todo:
            start = time.time()
            calls, record = train(cfg, model, caches, seed, a.device)
            record |= {"run": run, "preset": RUNS[run][0], "seed": seed, "epochs": epochs, "check": a.check,
                       "normalization": str(model.effective_normalization), "layers": list(cfg.segmentation.layers)}
            (out / f"seed{seed}.json").write_text(json.dumps(record, indent=1) + "\n")
            arrays = {f"{t}_{k}": v for t, (p, c) in calls.items()
                      for k, v in (("p_kelp", p.astype(np.float16)), ("call", c))}
            with open(out / "part.tmp", "wb") as f:
                np.savez_compressed(f, **arrays)
            (out / "part.tmp").rename(out / f"seed{seed}.npz")
            print(f"{run} seed {seed}: validation mIoU {record['kept']['val_miou']:.4f} at rate "
                  f"{record['kept']['learning_rate']}, epoch {record['kept']['epoch']}, {time.time() - start:.0f} s",
                  flush=True)
        del caches, model
        torch.cuda.empty_cache()


if __name__ == "__main__":
    main()
