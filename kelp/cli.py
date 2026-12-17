"""One entry point for the project's steps that are still in use: python -m kelp <command> [arguments].

Each command runs one module's main() with the arguments that follow it, exactly as the numbered script it came from
ran (the scripts are kept, unchanged, in legacy/2026-11/scripts/, and at git tag ran-2026-11). Run a command with
--help for its own arguments. Every command reads and writes data/ and outputs/ under the repository root
(kelp/config.py), as the scripts did.

    python -m kelp                      list the commands
    python -m kelp score <maps> --year 2024 --name <tag> ...
"""

import importlib
import sys

# command: (module, arguments put before the user's, the script it came from)
COMMANDS = {
    "kelpwatch": ("kelp.prep.kelpwatch", [], "01_kelpwatch_subset.py"),
    "habitat": ("kelp.prep.habitat", [], "02_habitat_stretches.py"),
    "labels": ("kelp.prep.labels", [], "03_build_labels.py"),
    "sst": ("kelp.prep.sst", [], "05_sst_anomalies.py"),
    "inspect": ("kelp.score", ["inspect"], "08_score_predictions.py inspect"),
    "score": ("kelp.score", ["score"], "08_score_predictions.py score"),
    "index-baseline": ("kelp.baseline.index", [], "20_index_baseline.py"),
    "index-confidence": ("kelp.baseline.confidence", [], "21_index_confidence.py"),
    "prereg-pool": ("kelp.baseline.prereg", [], "22_prereg_pool.py"),
    "handlabel-sample": ("kelp.handlabels.sample", [], "23_hand_label_sample.py"),
    "handlabel-estimate": ("kelp.handlabels.estimate", [], "24_hand_label_estimate.py"),
    "naip-confidence": ("kelp.handlabels.confidence", [], "25_naip_confidence.py"),
    "skema-compare": ("kelp.skema", [], "26_skema_compare.py"),
    "census-sample": ("kelp.handlabels.census_sample", [], "new (amendment 4)"),
    "census-estimate": ("kelp.handlabels.census_estimate", [], "new (amendment 4)"),
    "naip2022-sample": ("kelp.handlabels.naip2022_sample", [], "new (prereg_hand_labels_2022.md)"),
    "naip2022-estimate": ("kelp.handlabels.naip2022_estimate", [], "new (prereg_hand_labels_2022.md)"),
    "naip2022-scenes": ("kelp.handlabels.naip2022_scenes", [], "new (exploratory; docs/hand_labels.md)"),
    "naip2020-sample": ("kelp.handlabels.naip2020_sample", [], "new (prereg_hand_labels_2020.md)"),
    "naip2020-estimate": ("kelp.handlabels.naip2020_estimate", [], "new (prereg_hand_labels_2020.md)"),
    "landsat-naip-sample": ("kelp.handlabels.landsat_naip_sample", [], "exploratory (exploratory_landsat_naip.md)"),
    "landsat-naip-estimate": ("kelp.handlabels.landsat_naip_estimate", [], "exploratory (exploratory_landsat_naip.md)"),
    "naip-random-sample": ("kelp.handlabels.naip_random_sample", [], "exploratory (exploratory_random_sample.md)"),
    "naip-random-estimate": ("kelp.handlabels.naip_random_estimate", [], "exploratory (exploratory_random_sample.md)"),
    "random-test-sample": ("kelp.handlabels.random_test_sample", [], "new (plan_random_test_sample.md)"),
    "benchmark": ("kelp.benchmark", [], "new (plan_random_test_sample.md, step 5)"),
    "benchmark-score": ("kelp.benchmark_score", [], "new (plan_random_test_sample_comparisons.md)"),
    "benchmark-model-score": ("kelp.benchmark_model_score", [], "new (plan_random_test_sample_models.md)"),
    "label-budget": ("kelp.handlabels.label_budget", [], "exploratory (exploratory_label_budget.md)"),
    "label-budget-weighted": ("kelp.handlabels.label_budget_weighted", [],
                              "exploratory (exploratory_label_budget_weighted.md)"),
    "q3": ("kelp.q3", [], "new (prereg_Q3_sst.md)"),
    "q3-calibration": ("kelp.q3_calibration", [], "new (exploratory_q3_calibration.md)"),
    "seed-summary": ("kelp.seeds", [], "18_seed_summary.py"),
    "landsat": ("kelp.landsat", [], "new (prereg_landsat.md)"),
    "size": ("kelp.size", [], "new (prereg_model_size.md)"),
    "size-naip-sample": ("kelp.handlabels.size_naip_sample", [], "new (prereg_model_size.md)"),
    "size-naip-estimate": ("kelp.handlabels.size_naip_estimate", [], "new (prereg_model_size.md)"),
    "tune": ("kelp.tune", [], "new (prereg_model_size_tuned.md)"),
    "size-tuned": ("kelp.size_tuned", [], "new (prereg_model_size_tuned.md)"),
    "size-tuned-naip-sample": ("kelp.handlabels.size_tuned_naip_sample", [], "new (prereg_model_size_tuned.md)"),
    "size-tuned-naip-estimate": ("kelp.handlabels.size_tuned_naip_estimate", [], "new (prereg_model_size_tuned.md)"),
    "independent": ("kelp.independent", [], "new (prereg_independent_refs.md)"),
    "aviris-download": ("kelp.aviris.download", [], "new (prereg_aviris_2022.md)"),
    "aviris-reference": ("kelp.aviris.reference", [], "new (prereg_aviris_2022.md)"),
    "aviris-estimate": ("kelp.aviris.estimate", [], "new (prereg_aviris_2022.md)"),
}


def usage():
    lines = [__doc__.strip(), "", "Commands (module, and the numbered script it came from):"]
    lines += [f"  {c:<20}{m:<34}{s}" for c, (m, _, s) in COMMANDS.items()]
    return "\n".join(lines)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if not argv or argv[0] in ("-h", "--help"):
        print(usage())
        return 0
    cmd, rest = argv[0], argv[1:]
    if cmd not in COMMANDS:
        raise SystemExit(f"unknown command {cmd!r}\n\n{usage()}")
    module, first, _ = COMMANDS[cmd]
    # The program name argparse prints (kelp/score.py adds its own subcommand), and what kelp.prep.kelpwatch reads.
    sys.argv = ["kelp" if first else f"kelp {cmd}", *rest]
    return importlib.import_module(module).main([*first, *rest])
