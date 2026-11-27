import Mathlib

/-!
# The NAIP census bounds (amendment 4)

Every cell has a true class (kelp or not), and each map calls it kelp or not. Over the whole population, the
difference "cells OlmoEarth gets right minus cells Kelpwatch gets right" comes only from the cells where the two maps
disagree, because where they agree both are right or both are wrong.

`J` is the set of judged cells (hand-labelled with a class); the truth `y` is taken to be the hand label there.
`A` and `B` count the judged cells each map gets right, and `U` counts the disagreements left unjudged ("?").

* `census_bounds`: whatever the truth on the unjudged cells, the difference lies in `[A - B - U, A - B + U]`.
* `census_bounds_tight`: both ends are reached, so no narrower interval follows from the labels alone.
* `census_decides_a`, `census_decides_b`: the plan's decision rule is right whenever it decides.

Dividing by the number of cells (9,926) gives the bounds that `kelp/handlabels/census_estimate.py` reports.
-/

open Finset

namespace KelpProofs

variable {ι : Type*} [Fintype ι] [DecidableEq ι]

/-- The number of cells where the map `m` matches the truth `y`. -/
def hits (y m : ι → Bool) : ℕ := (univ.filter fun c => m c = y c).card

/-- The number of judged cells (in `J`) where the map `m` matches the label `y`. -/
def judgedHits (y m : ι → Bool) (J : Finset ι) : ℕ := (J.filter fun c => m c = y c).card

/-- The number of unjudged cells where the two maps disagree. -/
def unjudged (a b : ι → Bool) (J : Finset ι) : ℕ := ((univ \ J).filter fun c => a c ≠ b c).card

/-- One cell's part of `hits y a - hits y b`: 1, 0 or -1. -/
def gap (y a b : ι → Bool) (c : ι) : ℤ := (if a c = y c then 1 else 0) - (if b c = y c then 1 else 0)

/-- The truth that follows the labels on `J` and sides with the map `m` everywhere else. -/
def sideWith (y m : ι → Bool) (J : Finset ι) : ι → Bool := fun c => if c ∈ J then y c else m c

lemma card_filter_eq_sum (s : Finset ι) (p : ι → Prop) [DecidablePred p] :
    ((s.filter p).card : ℤ) = ∑ c ∈ s, (if p c then 1 else 0 : ℤ) := by
  rw [Finset.card_filter, Nat.cast_sum]
  refine Finset.sum_congr rfl fun c _ => ?_
  split_ifs <;> simp

lemma hits_sub (y a b : ι → Bool) : (hits y a : ℤ) - hits y b = ∑ c, gap y a b c := by
  simp only [hits, gap, card_filter_eq_sum, Finset.sum_sub_distrib]

lemma gap_eq_zero (y a b : ι → Bool) (c : ι) (h : a c = b c) : gap y a b c = 0 := by
  simp [gap, h]

lemma gap_bounds (y a b : ι → Bool) (c : ι) : -1 ≤ gap y a b c ∧ gap y a b c ≤ 1 := by
  unfold gap
  split_ifs <;> norm_num

lemma sum_gap_judged (y a b : ι → Bool) (J : Finset ι) :
    ∑ c ∈ J, gap y a b c = (judgedHits y a J : ℤ) - judgedHits y b J := by
  simp only [gap, judgedHits, Finset.sum_sub_distrib, card_filter_eq_sum]

lemma sum_gap_rest (y a b : ι → Bool) (J : Finset ι) :
    ∑ c ∈ univ \ J, gap y a b c = ∑ c ∈ (univ \ J).filter (fun c => a c ≠ b c), gap y a b c := by
  symm
  apply Finset.sum_filter_of_ne
  intro c _ hc h
  exact hc (gap_eq_zero y a b c h)

/-- The difference splits into the judged part `A - B` and a sum over the unjudged disagreements. -/
lemma hits_split (y a b : ι → Bool) (J : Finset ι) :
    (hits y a : ℤ) - hits y b = ((judgedHits y a J : ℤ) - judgedHits y b J) +
      ∑ c ∈ (univ \ J).filter (fun c => a c ≠ b c), gap y a b c := by
  rw [hits_sub, ← Finset.sum_sdiff (Finset.subset_univ J), sum_gap_rest, sum_gap_judged y a b J]
  ring

lemma sum_le_card (s : Finset ι) (f : ι → ℤ) (h : ∀ c ∈ s, f c ≤ 1) : ∑ c ∈ s, f c ≤ s.card := by
  calc ∑ c ∈ s, f c ≤ ∑ _c ∈ s, (1 : ℤ) := Finset.sum_le_sum h
    _ = s.card := by simp

lemma neg_card_le_sum (s : Finset ι) (f : ι → ℤ) (h : ∀ c ∈ s, -1 ≤ f c) :
    -(s.card : ℤ) ≤ ∑ c ∈ s, f c := by
  calc -(s.card : ℤ) = ∑ _c ∈ s, (-1 : ℤ) := by simp
    _ ≤ ∑ c ∈ s, f c := Finset.sum_le_sum h

/-- **The census interval.** Whatever the truth on the unjudged cells, the difference in correct cells lies within
`A - B - U` and `A - B + U`. -/
theorem census_bounds (y a b : ι → Bool) (J : Finset ι) :
    (judgedHits y a J : ℤ) - judgedHits y b J - unjudged a b J ≤ (hits y a : ℤ) - hits y b ∧
    (hits y a : ℤ) - hits y b ≤ (judgedHits y a J : ℤ) - judgedHits y b J + unjudged a b J := by
  have h := hits_split y a b J
  have hup : ∑ c ∈ (univ \ J).filter (fun c => a c ≠ b c), gap y a b c ≤ (unjudged a b J : ℤ) :=
    sum_le_card _ _ fun c _ => (gap_bounds y a b c).2
  have hlo : -(unjudged a b J : ℤ) ≤ ∑ c ∈ (univ \ J).filter (fun c => a c ≠ b c), gap y a b c :=
    neg_card_le_sum _ _ fun c _ => (gap_bounds y a b c).1
  constructor <;> linarith

lemma judgedHits_sideWith (y m n : ι → Bool) (J : Finset ι) :
    judgedHits (sideWith y m J) n J = judgedHits y n J := by
  unfold judgedHits
  congr 1
  apply Finset.filter_congr
  intro c hc
  simp [sideWith, hc]

lemma rest_sideWith_a (y a b : ι → Bool) (J : Finset ι) :
    ∑ c ∈ (univ \ J).filter (fun c => a c ≠ b c), gap (sideWith y a J) a b c = (unjudged a b J : ℤ) := by
  rw [unjudged, Finset.card_eq_sum_ones, Nat.cast_sum]
  refine Finset.sum_congr rfl fun c hc => ?_
  have hc' := Finset.mem_filter.mp hc
  have hJ : c ∉ J := (Finset.mem_sdiff.mp hc'.1).2
  have h1 : sideWith y a J c = a c := by simp [sideWith, hJ]
  unfold gap
  rw [h1, if_pos (rfl : a c = a c), if_neg (Ne.symm hc'.2)]
  norm_num

lemma rest_sideWith_b (y a b : ι → Bool) (J : Finset ι) :
    ∑ c ∈ (univ \ J).filter (fun c => a c ≠ b c), gap (sideWith y b J) a b c = -(unjudged a b J : ℤ) := by
  rw [unjudged, Finset.card_eq_sum_ones, Nat.cast_sum, ← Finset.sum_neg_distrib]
  refine Finset.sum_congr rfl fun c hc => ?_
  have hc' := Finset.mem_filter.mp hc
  have hJ : c ∉ J := (Finset.mem_sdiff.mp hc'.1).2
  have h1 : sideWith y b J c = b c := by simp [sideWith, hJ]
  unfold gap
  rw [h1, if_neg hc'.2, if_pos (rfl : b c = b c)]
  norm_num

/-- **The interval cannot be narrower.** The truth that keeps the labels and sides with OlmoEarth (`a`) on every
unjudged cell reaches the upper end; the one that sides with Kelpwatch (`b`) reaches the lower end. -/
theorem census_bounds_tight (y a b : ι → Bool) (J : Finset ι) :
    (hits (sideWith y a J) a : ℤ) - hits (sideWith y a J) b =
        (judgedHits y a J : ℤ) - judgedHits y b J + unjudged a b J ∧
    (hits (sideWith y b J) a : ℤ) - hits (sideWith y b J) b =
        (judgedHits y a J : ℤ) - judgedHits y b J - unjudged a b J := by
  constructor
  · have h := rest_sideWith_a y a b J
    rw [hits_split (sideWith y a J) a b J, judgedHits_sideWith, judgedHits_sideWith]
    linarith
  · have h := rest_sideWith_b y a b J
    rw [hits_split (sideWith y b J) a b J, judgedHits_sideWith, judgedHits_sideWith]
    linarith

/-- The plan's rule "OlmoEarth is closer to NAIP when the lower bound is above 0" is never wrong. -/
theorem census_decides_a (y a b : ι → Bool) (J : Finset ι)
    (h : 0 < (judgedHits y a J : ℤ) - judgedHits y b J - unjudged a b J) : hits y b < hits y a := by
  have := (census_bounds y a b J).1
  have h' : (hits y b : ℤ) < hits y a := by linarith
  exact_mod_cast h'

/-- The plan's rule "Kelpwatch is closer to NAIP when the upper bound is below 0" is never wrong. -/
theorem census_decides_b (y a b : ι → Bool) (J : Finset ι)
    (h : (judgedHits y a J : ℤ) - judgedHits y b J + unjudged a b J < 0) : hits y a < hits y b := by
  have := (census_bounds y a b J).2
  have h' : (hits y a : ℤ) < hits y b := by linarith
  exact_mod_cast h'

end KelpProofs

#print axioms KelpProofs.census_bounds
#print axioms KelpProofs.census_bounds_tight
#print axioms KelpProofs.census_decides_a
#print axioms KelpProofs.census_decides_b
