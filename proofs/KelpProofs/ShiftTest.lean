import Mathlib

/-!
# Circular-shift tests (Q3)

A shift test compares the statistic of the real alignment of two series with the statistics of shifted alignments.
Write `T k` for the statistic of alignment `k`. Under the null hypothesis (each series stationary, the two
independent), the real alignment is equally likely to be any of them, so a p-value is valid when, for every list of
statistics, at most `c` alignments could be given a p-value of `c` out of the total or less.

* `full_rank_count`: comparing each alignment with all of them (itself included) passes this check.
* `window_rank_count`: comparing each alignment only with the alignments far from it (the Q3 plan's rule) weakens
  the guarantee to at most `c + w` alignments, where `w` is the number of near alignments. `q3_floor_rate` below
  shows the bound `c` is in fact exceeded.

The Q3 case: 97 quarters, near means fewer than 8 quarters apart (so 15 alignments, the shifts 8 to 89 being the far
ones), and the statistic is the largest of 5 lags. With `g u` the absolute correlation at offset `u` (SST `u`
quarters before canopy), the statistic of shift `s` is the largest `g` over offsets `s` to `s + 4`.

* `q3_floor_count`, `q3_floor_rate`: if one offset has the largest `g`, the 5 shifts whose window holds it all get
  the plan's smallest p-value, 1/83. So under the null that p-value comes up at least 5 times in 97, more than 1 in
  20, not 1 in 83.
* `q3_window_rate`: no more than 18 of the 97 alignments can get p < 0.05 under the plan's rule.
* `full_shift_never_below`: if every alignment is compared with all 97 instead, which is valid, the p-value is
  never below 5/97, so the test can never reach p < 0.05 with this statistic.

The statistic here is idealized: in the code each lag drops its first quarters and the two missing SST quarters, so
the five values only nearly tie. The calibration job measures what the real code does.
-/

open Finset

namespace KelpProofs

section General

variable {ι α : Type*} [Fintype ι] [DecidableEq ι] [LinearOrder α]

/-- How many alignments have a statistic at least as large as alignment `k`'s, `k` itself included. -/
def atLeast (T : ι → α) (k : ι) : ℕ := (univ.filter fun t => T k ≤ T t).card

/-- **Comparing with every alignment is valid.** At most `c` alignments have at most `c` alignments at least as
large as themselves. -/
theorem full_rank_count (T : ι → α) (c : ℕ) :
    (univ.filter fun k => atLeast T k ≤ c).card ≤ c := by
  rcases (univ.filter fun k => atLeast T k ≤ c).eq_empty_or_nonempty with h | h
  · rw [h, Finset.card_empty]
    exact Nat.zero_le c
  · obtain ⟨k, hk, hmin⟩ := Finset.exists_min_image _ T h
    have hsub : (univ.filter fun j => atLeast T j ≤ c) ⊆ univ.filter fun t => T k ≤ T t := by
      intro t ht
      exact Finset.mem_filter.mpr ⟨Finset.mem_univ t, hmin t ht⟩
    exact (Finset.card_le_card hsub).trans (Finset.mem_filter.mp hk).2

/-- How many alignments far from `k` have a statistic at least as large as `k`'s (the near ones are not used). -/
def farAtLeast (near : ι → ι → Prop) [DecidableRel near] (T : ι → α) (k : ι) : ℕ :=
  (univ.filter fun t => ¬ near k t ∧ T k ≤ T t).card

/-- **Comparing only with far alignments.** If each alignment has at most `w` near alignments, at most `c + w`
alignments have at most `c` far alignments at least as large as themselves. -/
theorem window_rank_count (near : ι → ι → Prop) [DecidableRel near] (w : ℕ)
    (hw : ∀ k, (univ.filter fun t => near k t).card ≤ w) (T : ι → α) (c : ℕ) :
    (univ.filter fun k => farAtLeast near T k ≤ c).card ≤ c + w := by
  rcases (univ.filter fun k => farAtLeast near T k ≤ c).eq_empty_or_nonempty with h | h
  · rw [h, Finset.card_empty]
    exact Nat.zero_le _
  · obtain ⟨k, hk, hmin⟩ := Finset.exists_min_image _ T h
    have hsub : (univ.filter fun j => farAtLeast near T j ≤ c) ⊆
        (univ.filter fun t => ¬ near k t ∧ T k ≤ T t) ∪ univ.filter fun t => near k t := by
      intro t ht
      simp only [Finset.mem_union, Finset.mem_filter, Finset.mem_univ, true_and]
      by_cases hn : near k t
      · exact Or.inr hn
      · exact Or.inl ⟨hn, hmin t ht⟩
    calc (univ.filter fun j => farAtLeast near T j ≤ c).card
        ≤ ((univ.filter fun t => ¬ near k t ∧ T k ≤ T t) ∪ univ.filter fun t => near k t).card :=
          Finset.card_le_card hsub
      _ ≤ (univ.filter fun t => ¬ near k t ∧ T k ≤ T t).card + (univ.filter fun t => near k t).card :=
          Finset.card_union_le _ _
      _ ≤ c + w := Nat.add_le_add (Finset.mem_filter.mp hk).2 (hw k)

end General

section Q3

/-- Alignment `s` moved on by `i` quarters, wrapping around the 97 quarters. -/
def step (s : Fin 97) (i : ℕ) : Fin 97 := ⟨(s.val + i) % 97, Nat.mod_lt _ (by norm_num)⟩

/-- Alignment `t` is near `s` when it is fewer than 8 quarters away either way: the plan uses shifts 8 to 89 only. -/
def near97 (s t : Fin 97) : Prop := (t.val + 97 - s.val) % 97 < 8 ∨ 89 < (t.val + 97 - s.val) % 97

instance near97.decidable : DecidableRel near97 := fun s t =>
  inferInstanceAs (Decidable ((t.val + 97 - s.val) % 97 < 8 ∨ 89 < (t.val + 97 - s.val) % 97))

lemma near97_card (k : Fin 97) : (univ.filter fun t => near97 k t).card ≤ 15 := by
  have hsub : (univ.filter fun t => near97 k t) ⊆
      (Finset.range 15).image (fun e => step k ((e + 90) % 97)) := by
    intro t ht
    have hn : near97 k t := (Finset.mem_filter.mp ht).2
    unfold near97 at hn
    have h1 := t.isLt
    have h2 := k.isLt
    rw [Finset.mem_image]
    refine ⟨((t.val + 97 - k.val) % 97 + 7) % 97, ?_, ?_⟩
    · rw [Finset.mem_range]
      omega
    · apply Fin.ext
      show (k.val + (((t.val + 97 - k.val) % 97 + 7) % 97 + 90) % 97) % 97 = t.val
      omega
  calc (univ.filter fun t => near97 k t).card
      ≤ ((Finset.range 15).image (fun e => step k ((e + 90) % 97))).card := Finset.card_le_card hsub
    _ ≤ (Finset.range 15).card := Finset.card_image_le
    _ = 15 := Finset.card_range 15

/-- **The plan's rule, Q3 numbers.** p < 0.05 means at most 3 far shifts at least as large (p = 4/83 or less).
No more than 18 of the 97 alignments can get that (a valid test would allow 4). -/
theorem q3_window_rate {α : Type*} [LinearOrder α] (T : Fin 97 → α) :
    (univ.filter fun k => farAtLeast near97 T k ≤ 3).card ≤ 18 :=
  window_rank_count near97 15 near97_card T 3

variable {α : Type*} [LinearOrder α]

/-- The idealized Q3 statistic at alignment `s`: the largest value of `g` over lags 0 to 4. -/
def T5 (g : Fin 97 → α) (s : Fin 97) : α :=
  max (g (step s 0)) (max (g (step s 1)) (max (g (step s 2)) (max (g (step s 3)) (g (step s 4)))))

lemma near_of_step_eq (s t : Fin 97) (i j : ℕ) (hi : i ≤ 4) (hj : j ≤ 4) (h : step s i = step t j) :
    near97 s t := by
  have hv : (s.val + i) % 97 = (t.val + j) % 97 := congrArg Fin.val h
  have hs := s.isLt
  have ht := t.isLt
  show (t.val + 97 - s.val) % 97 < 8 ∨ 89 < (t.val + 97 - s.val) % 97
  omega

lemma le_T5 (g : Fin 97 → α) (s : Fin 97) (i : ℕ) (hi : i ≤ 4) : g (step s i) ≤ T5 g s := by
  unfold T5
  interval_cases i <;> simp [le_max_iff]

lemma T5_le (g : Fin 97 → α) (u : Fin 97) (hu : ∀ v, g v ≤ g u) (s : Fin 97) : T5 g s ≤ g u := by
  unfold T5
  simp only [max_le_iff]
  exact ⟨hu _, hu _, hu _, hu _, hu _⟩

lemma T5_lt (g : Fin 97 → α) (u : Fin 97) (hu : ∀ v, v ≠ u → g v < g u) (t : Fin 97)
    (ht : ∀ j, j ≤ 4 → step t j ≠ u) : T5 g t < g u := by
  unfold T5
  simp only [max_lt_iff]
  exact ⟨hu _ (ht 0 (by norm_num)), hu _ (ht 1 (by norm_num)), hu _ (ht 2 (by norm_num)),
    hu _ (ht 3 (by norm_num)), hu _ (ht 4 (by norm_num))⟩

/-- A shift whose window holds the offset with the largest `g` has no far shift at least as large. -/
theorem plateau_floor (g : Fin 97 → α) (u : Fin 97) (hu : ∀ v, v ≠ u → g v < g u)
    (s : Fin 97) (i : ℕ) (hi : i ≤ 4) (hs : step s i = u) :
    farAtLeast near97 (T5 g) s = 0 := by
  unfold farAtLeast
  rw [Finset.card_eq_zero, Finset.filter_eq_empty_iff]
  intro t _ ht
  obtain ⟨hfar, hle⟩ := ht
  have hge : g u ≤ T5 g s := by
    rw [← hs]
    exact le_T5 g s i hi
  have hne : ∀ j, j ≤ 4 → step t j ≠ u := fun j hj htj =>
    hfar (near_of_step_eq s t i j hi hj (hs.trans htj.symm))
  exact lt_irrefl _ (lt_of_lt_of_le (T5_lt g u hu t hne) (hge.trans hle))

lemma step_back (u : Fin 97) (i : ℕ) (hi : i < 5) : step (step u (97 - i)) i = u := by
  apply Fin.ext
  show ((u.val + (97 - i)) % 97 + i) % 97 = u.val
  have := u.isLt
  omega

lemma card_back (u : Fin 97) : ((Finset.range 5).image (fun i => step u (97 - i))).card = 5 := by
  have hinj : Set.InjOn (fun i => step u (97 - i)) (Finset.range 5 : Set ℕ) := by
    intro i hi j hj hij
    rw [Finset.mem_coe, Finset.mem_range] at hi hj
    have hv : (u.val + (97 - i)) % 97 = (u.val + (97 - j)) % 97 := congrArg Fin.val hij
    have := u.isLt
    omega
  rw [Finset.card_image_of_injOn hinj, Finset.card_range]

/-- **Five shifts share the smallest p-value.** If one offset has the largest `g`, at least 5 of the 97 alignments
have no far shift at least as large, so each gets p = 1/83 under the plan's rule. -/
theorem q3_floor_count (g : Fin 97 → α) (u : Fin 97) (hu : ∀ v, v ≠ u → g v < g u) :
    5 ≤ (univ.filter fun s => farAtLeast near97 (T5 g) s = 0).card := by
  have hsub : (Finset.range 5).image (fun i => step u (97 - i)) ⊆
      univ.filter fun s => farAtLeast near97 (T5 g) s = 0 := by
    intro s hs
    simp only [Finset.mem_image, Finset.mem_range] at hs
    obtain ⟨i, hi, rfl⟩ := hs
    refine Finset.mem_filter.mpr ⟨Finset.mem_univ _, ?_⟩
    exact plateau_floor g u hu _ i (by omega) (step_back u i hi)
  calc 5 = ((Finset.range 5).image (fun i => step u (97 - i))).card := (card_back u).symm
    _ ≤ _ := Finset.card_le_card hsub

/-- So under the null the plan's smallest p-value, 1/83 (about 0.012), comes up more than 1 time in 20. -/
theorem q3_floor_rate (g : Fin 97 → α) (u : Fin 97) (hu : ∀ v, v ≠ u → g v < g u) :
    97 < 20 * (univ.filter fun s => farAtLeast near97 (T5 g) s = 0).card := by
  have := q3_floor_count g u hu
  omega

/-- With all 97 alignments compared, every alignment has at least 5 alignments at least as large as itself. -/
theorem full_shift_floor (g : Fin 97 → α) (u : Fin 97) (hu : ∀ v, g v ≤ g u) (s : Fin 97) :
    5 ≤ atLeast (T5 g) s := by
  have hsub : (Finset.range 5).image (fun i => step u (97 - i)) ⊆ univ.filter fun t => T5 g s ≤ T5 g t := by
    intro t ht
    simp only [Finset.mem_image, Finset.mem_range] at ht
    obtain ⟨i, hi, rfl⟩ := ht
    refine Finset.mem_filter.mpr ⟨Finset.mem_univ _, ?_⟩
    calc T5 g s ≤ g u := T5_le g u hu s
      _ = g (step (step u (97 - i)) i) := by rw [step_back u i hi]
      _ ≤ T5 g (step u (97 - i)) := le_T5 g _ i (by omega)
  calc 5 = ((Finset.range 5).image (fun i => step u (97 - i))).card := (card_back u).symm
    _ ≤ atLeast (T5 g) s := Finset.card_le_card hsub

/-- **The valid version cannot reach 0.05.** Comparing with all 97 alignments, the p-value (alignments at least as
large, over 97) is above 1/20 for every alignment and every `g`. -/
theorem full_shift_never_below (g : Fin 97 → α) (s : Fin 97) : 97 < 20 * atLeast (T5 g) s := by
  obtain ⟨u, -, hu⟩ := Finset.exists_max_image Finset.univ g ⟨0, Finset.mem_univ _⟩
  have := full_shift_floor g u (fun v => hu v (Finset.mem_univ v)) s
  omega

end Q3

end KelpProofs

#print axioms KelpProofs.full_rank_count
#print axioms KelpProofs.window_rank_count
#print axioms KelpProofs.q3_window_rate
#print axioms KelpProofs.q3_floor_rate
#print axioms KelpProofs.full_shift_never_below
