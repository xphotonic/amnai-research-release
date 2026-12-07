/-
Released under the Apache 2.0 license; see LICENSE.
-/
import MellinConjugation.FourierConjugation
import MellinConjugation.ScaleReflection

/-!
# Mellin readout under conjugation and weighted reciprocal reflection

The transforms remain the independent integral definitions in `MellinFourier`.
`scaleConj` is conjugation followed by weighted reciprocal reflection. It is
not the Hilbert-space adjoint of an operator. On `x > 0` it is
`x ^ (-2 * c) • conj (f (1 / x))`.

Integral identities below use Mathlib's totalized Bochner integrals. Explicit
convergence equivalences and `HasMellin` results record their analytic domain.
-/

noncomputable section
open Complex Real MeasureTheory
open scoped ComplexConjugate

namespace MellinFourier

/-- Conjugation followed by weighted reflection of the positive scale. -/
def scaleConj (c : ℝ) (f : ℝ → ℂ) : ℝ → ℂ :=
  scaleReflect c (signalConj f)

/-- The combined operation has the stated power-law formula on positive scales. -/
theorem scaleConj_eq_rpow (c : ℝ) (f : ℝ → ℂ) {x : ℝ} (hx : 0 < x) :
    scaleConj c f x = x ^ (-2 * c) • conj (f (x⁻¹)) := by
  exact scaleReflect_eq_rpow c (signalConj f) hx

/-- Conjugation and the real-weighted reciprocal reflection commute. -/
theorem scaleReflect_signalConj (c : ℝ) (f : ℝ → ℂ) :
    scaleReflect c (signalConj f) = signalConj (scaleReflect c f) := by
  funext x
  exact scaleReflect_conj c f x

/-- Applying the combined operation twice returns the input. -/
theorem scaleConj_involutive (c : ℝ) : Function.Involutive (scaleConj c) := by
  intro f
  unfold scaleConj
  rw [← scaleReflect_signalConj, signalConj_involutive]
  exact scaleReflect_involutive c f

/-- In log coordinates the combined operation is conjugation and reflection. -/
theorem logPull_scaleConj (c : ℝ) (f : ℝ → ℂ) (u : ℝ) :
    logPull c (scaleConj c f) u = conj (logPull c f (-u)) := by
  rw [scaleConj, logPull_scaleReflect, logPull_signalConj]
  rfl

/-- Weighted reciprocal reflection reverses the Mellin frequency. -/
theorem mellinRead_scaleReflect (c : ℝ) (f : ℝ → ℂ) (omega : ℝ) :
    mellinRead c (scaleReflect c f) omega = mellinRead c f (-omega) := by
  rw [mellinRead_eq_angularFourier_logPull,
    mellinRead_eq_angularFourier_logPull]
  have h : logPull c (scaleReflect c f) = fun u => logPull c f (-u) := by
    funext u
    exact logPull_scaleReflect c f u
  rw [h]
  exact angularFourier_reflection (logPull c f) omega

/-- Combining the two frequency reversals leaves the frequency unchanged. -/
theorem mellinRead_scaleConj (c : ℝ) (f : ℝ → ℂ) (omega : ℝ) :
    mellinRead c (scaleConj c f) omega = conj (mellinRead c f omega) := by
  rw [scaleConj, mellinRead_scaleReflect, mellinRead_signalConj]
  simp

/-- Operator form of the conjugation-and-reflection identity. -/
theorem mellinRead_comp_scaleConj (c : ℝ) :
    mellinRead c ∘ scaleConj c = signalConj ∘ mellinRead c := by
  funext f omega
  exact mellinRead_scaleConj c f omega

/-- The normalization can be cancelled without changing the integral identity. -/
theorem normalization_ne_zero : normalization ≠ 0 := by
  unfold normalization
  exact inv_ne_zero (ne_of_gt (Real.sqrt_pos.2 (mul_pos (by norm_num) Real.pi_pos)))

/-- The same combined symmetry for the unnormalized Mellin integral. -/
theorem mellin_scaleConj (c : ℝ) (f : ℝ → ℂ) (omega : ℝ) :
    mellin (scaleConj c f) (spectralParameter c omega) =
      conj (mellin f (spectralParameter c omega)) := by
  apply smul_right_injective ℂ normalization_ne_zero
  simpa only [mellinRead, RCLike.conj_smul] using mellinRead_scaleConj c f omega

/-- Conjugation preserves actual Mellin convergence on the fixed real line. -/
theorem mellinConvergent_signalConj_iff (c omega : ℝ) (f : ℝ → ℂ) :
    MellinConvergent (signalConj f) (spectralParameter c omega) ↔
      MellinConvergent f (spectralParameter c omega) := by
  simp only [mellinConvergent_iff_logPull_integrable,
    logPull_signalConj, integrable_signalConj_iff]

/-- Weighted reflection preserves actual Mellin convergence on the same line. -/
theorem mellinConvergent_scaleReflect_iff (c omega : ℝ) (f : ℝ → ℂ) :
    MellinConvergent (scaleReflect c f) (spectralParameter c omega) ↔
      MellinConvergent f (spectralParameter c omega) := by
  simp only [mellinConvergent_iff_logPull_integrable,
    integrable_logPull_scaleReflect_iff]

/-- Their composition preserves the same actual convergence domain. -/
theorem mellinConvergent_scaleConj_iff (c omega : ℝ) (f : ℝ → ℂ) :
    MellinConvergent (scaleConj c f) (spectralParameter c omega) ↔
      MellinConvergent f (spectralParameter c omega) := by
  rw [scaleConj, mellinConvergent_scaleReflect_iff, mellinConvergent_signalConj_iff]

/-- Under explicit convergence, the combined symmetry gives a convergent
unnormalized Mellin integral with the conjugate value. -/
theorem hasMellin_scaleConj (c omega : ℝ) (f : ℝ → ℂ)
    (hf : MellinConvergent f (spectralParameter c omega)) :
    HasMellin (scaleConj c f) (spectralParameter c omega)
      (conj (mellin f (spectralParameter c omega))) := by
  exact ⟨(mellinConvergent_scaleConj_iff c omega f).2 hf, mellin_scaleConj c f omega⟩

end MellinFourier
