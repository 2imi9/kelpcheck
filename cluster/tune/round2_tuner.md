# Round 2 of the search: the tuner's choice

Round 1 of the training-settings search in
[`prereg_model_size_tuned.md`](../../protocols/model_size/prereg_model_size_tuned.md) was scored on 2026-12-03 (fit
array 2041989, score job 2041990). Its fits took 87.7 B200 GPU minutes, so an F2 was allowed. Base keeps C0, since no
challenger's round-1 mean S is above C0's, and has no round 2. Tiny goes on with F1 = C5 on seeds 2, 3 and 4.

The tuner, the Claude Fable agent that designed the search, was then given only round 1's `for_tuner.json` and the
plan's F2 rules, and asked for one F2 for Tiny or none. Its answer, as given:

> F2: lr 1e-4; layer decay 0.9; epochs 50; schedule cosine; freeze epochs 0; clip 1.0
>
> Reason: For Tiny, round 1 points one way: more learning rate reaching the encoder helps. At lr 1e-4, moving layer
> decay from 0.65 (C2, mean S 0.9285) to 0.80 (C5, 0.9398) gained 0.011, about 2 sd, on both seeds. Raising lr to 3e-4
> at decay 0.65 (C4, 0.9353) gained less and made the val curve jumpy, with late-epoch F1 falling back below its peak.
> Lowering lr to 3e-5 (C3, 0.9266) lost the gain even with decay 0.80. So the best point sits at the edge of the tested
> decay range, and F2 takes one more step along that axis only: decay 0.9 at C5's lr, with everything else as C5. It
> differs from C5 in one setting, so the result reads cleanly. Epochs stay at 50 because C5's kelp F1 was flat by
> epochs 39 to 43. No freeze, because C5 trained stably from epoch 1. Risk is low under the pick rule: F2 displaces C5
> only if its mean S is higher, and C5 already leads C0 by 0.0125 (2.5 sd).

`tiny_f2.yaml` is that point: `tiny_c5.yaml` with layer decay 0.9. `round2.txt` lists C5's seeds 2, 3 and 4 and F2's
seeds 0, 1 and 2.
