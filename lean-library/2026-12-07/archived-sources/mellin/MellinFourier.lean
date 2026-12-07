/-
Released under the Apache 2.0 license; see LICENSE.
The convergence proof adapts portions of Mathlib/Analysis/MellinInversion.lean:
Copyright (c) 2024 Lawrence Wu. All rights reserved.
Author of the adapted upstream portions: Lawrence Wu.
-/
import Mathlib.Analysis.MellinInversion

/-!
# Mellin readout as Fourier readout in logarithmic coordinates

Pinned environment: Lean 4.19.0, mathlib v4.19.0.

Each transform is defined independently, using its corresponding mathlib integral.
The analytic change of variables is the proved mathlib theorem
`mellin_eq_fourierIntegral`; it is not an assumption or a defining equation here.

Fourier convention: exp (-I * omega * u), with normalization 1 / sqrt (2*pi).
Mellin convention: s = c - I*omega, with the same normalization.

The equality theorem concerns mathlib's totalized Bochner integrals. Existence
of a convergent readout must be tracked separately using `MellinConvergent`.
-/

noncomputable section

open Complex Real MeasureTheory Set
open scoped FourierTransform

namespace MellinFourier

/-- The complex argument on the vertical Mellin line, in our sign convention. -/
def spectralParameter (c omega : ℝ) : ℂ :=
  (c : ℂ) - (omega : ℂ) * Complex.I

/-- Re-express a signal on the logarithmic coordinate, with its real weight. -/
def logPull (c : ℝ) (f : ℝ → ℂ) (u : ℝ) : ℂ :=
  Real.exp (c * u) • f (Real.exp u)

/-- Symmetric Fourier/Mellin normalization. -/
def normalization : ℝ := (Real.sqrt (2 * Real.pi))⁻¹

/-- Angular-frequency Fourier transform. Mathlib uses cycles per unit. -/
def angularFourier (g : ℝ → ℂ) (omega : ℝ) : ℂ :=
  normalization • Real.fourierIntegral g (omega / (2 * Real.pi))

/-- Mellin readout defined independently using the actual Mellin integral. -/
def mellinRead (c : ℝ) (f : ℝ → ℂ) (omega : ℝ) : ℂ :=
  normalization • mellin f (spectralParameter c omega)

@[simp] theorem spectralParameter_re (c omega : ℝ) :
    (spectralParameter c omega).re = c := by
  simp [spectralParameter]

@[simp] theorem spectralParameter_im (c omega : ℝ) :
    (spectralParameter c omega).im = -omega := by
  simp [spectralParameter]

/-- Reflection changes the sign of the Fourier frequency. -/
theorem fourier_reflection (g : ℝ → ℂ) (xi : ℝ) :
    Real.fourierIntegral (fun u => g (-u)) xi =
      Real.fourierIntegral g (-xi) := by
  rw [← Real.fourierIntegralInv_eq_fourierIntegral_comp_neg,
    Real.fourierIntegralInv_eq_fourierIntegral_neg]

/-- The unnormalized integral identity, obtained by actual substitution. -/
theorem mellin_eq_fourier_logPull (c omega : ℝ) (f : ℝ → ℂ) :
    mellin f (spectralParameter c omega) =
      Real.fourierIntegral (logPull c f) (omega / (2 * Real.pi)) := by
  rw [mellin_eq_fourierIntegral]
  simp only [spectralParameter_re, spectralParameter_im]
  have hreflect :
      (fun u : ℝ => Real.exp (-c * u) • f (Real.exp (-u))) =
        (fun u : ℝ => logPull c f (-u)) := by
    funext u
    simp [logPull, mul_neg, neg_mul]
  rw [hreflect, fourier_reflection]
  congr 1
  ring

/-- The requested equality at each angular frequency. -/
theorem mellinRead_eq_angularFourier_logPull
    (c : ℝ) (f : ℝ → ℂ) (omega : ℝ) :
    mellinRead c f omega = angularFourier (logPull c f) omega := by
  unfold mellinRead angularFourier
  rw [mellin_eq_fourier_logPull]

/-- The full operator identity M_c = F composed with U_c. -/
theorem mellinRead_eq_fourier_comp_logPull (c : ℝ) :
    mellinRead c = angularFourier ∘ logPull c := by
  funext f omega
  exact mellinRead_eq_angularFourier_logPull c f omega

/-- Expose the defining Mellin integral so that the claim is reviewable. -/
theorem mellinRead_integral (c : ℝ) (f : ℝ → ℂ) (omega : ℝ) :
    mellinRead c f omega = normalization •
      ∫ x : ℝ in Ioi 0, (x : ℂ) ^ (spectralParameter c omega - 1) • f x := by
  rfl

/-- Expose the angular-frequency Fourier integral and its normalization. -/
theorem angularFourier_integral (g : ℝ → ℂ) (omega : ℝ) :
    angularFourier g omega = normalization •
      ∫ u : ℝ, Complex.exp ((-(omega * u) : ℝ) * Complex.I) • g u := by
  unfold angularFourier
  rw [Real.fourierIntegral_real_eq_integral_exp_smul]
  congr 1
  apply integral_congr_ae
  filter_upwards [] with u
  have hphase : -2 * Real.pi * u * (omega / (2 * Real.pi)) = -(omega * u) := by
    field_simp [Real.pi_ne_zero]
    ring
  rw [hphase]

/-- A convergent unnormalized Mellin integral has the stated Fourier integral value. -/
theorem hasMellin_fourier_value (c omega : ℝ) (f : ℝ → ℂ)
    (hf : MellinConvergent f (spectralParameter c omega)) :
    HasMellin f (spectralParameter c omega)
      (Real.fourierIntegral (logPull c f) (omega / (2 * Real.pi))) := by
  exact ⟨hf, mellin_eq_fourier_logPull c omega f⟩

end MellinFourier

/-! ## Convergence under the positive logarithmic coordinate -/

namespace MellinReadoutConvergence

variable {E : Type*} [NormedAddCommGroup E] [NormedSpace ℂ E]

private theorem exp_deriv_aux :
    ∀ u ∈ (univ : Set ℝ),
      HasDerivWithinAt Real.exp (Real.exp u) univ u :=
  fun u _ => (Real.hasDerivAt_exp u).hasDerivWithinAt

private theorem exp_image_aux :
    Real.exp '' (univ : Set ℝ) = Ioi 0 := by
  rw [Set.image_univ, Real.range_exp]

private theorem exp_mellin_kernel (u : ℝ) (s : ℂ) (z : E) :
    Real.exp u • (Real.exp u : ℂ) ^ (s - 1) • z =
      Complex.exp (s * u) • z := by
  change (Real.exp u : ℂ) • _ = _ • z
  rw [← smul_assoc, smul_eq_mul]
  push_cast
  conv in Complex.exp _ * _ => lhs; rw [← Complex.cpow_one (Complex.exp _)]
  rw [← Complex.cpow_add _ _ (Complex.exp_ne_zero _),
    Complex.cpow_def_of_ne_zero (Complex.exp_ne_zero _),
    Complex.log_exp (by norm_num; exact Real.pi_pos)
      (by simpa using Real.pi_nonneg)]
  ring_nf

/-- Exact convergence equivalence after the exponential change of variables. -/
theorem mellinConvergent_iff_integrable_exp (f : ℝ → E) (s : ℂ) :
    MellinConvergent f s ↔
      Integrable (fun u : ℝ => Complex.exp (s * u) • f (Real.exp u)) := by
  rw [MellinConvergent, ← exp_image_aux,
    integrableOn_image_iff_integrableOn_abs_deriv_smul
      MeasurableSet.univ exp_deriv_aux Real.exp_injective.injOn]
  simp only [abs_of_pos (Real.exp_pos _), exp_mellin_kernel,
    IntegrableOn, Measure.restrict_univ]

/-- On a real Mellin line, convergence is integrability of the weighted log readout. -/
theorem mellinConvergent_real_iff_integrable_log (f : ℝ → E) (c : ℝ) :
    MellinConvergent f (c : ℂ) ↔
      Integrable (fun u : ℝ => Real.exp (c * u) • f (Real.exp u)) := by
  rw [mellinConvergent_iff_integrable_exp]
  norm_cast

private theorem exp_complex_readout (s : ℂ) (u : ℝ) (z : E) :
    Complex.exp (s * u) • z =
      Real.probChar (s.im * u) •
        (Real.exp (s.re * u) • z) := by
  have h : Complex.exp (s * u) =
      Complex.exp ((s.im * u : ℝ) * Complex.I) *
        (Real.exp (s.re * u) : ℂ) := by
    rw [Complex.ofReal_exp, ← Complex.exp_add]
    congr 1
    apply Complex.ext <;> simp
  rw [h, mul_smul, Circle.smul_def, Real.probChar_apply]
  norm_cast

/-- Frequency modulation does not change convergence on a fixed Mellin line. -/
theorem mellinConvergent_iff_integrable_log (f : ℝ → E) (s : ℂ) :
    MellinConvergent f s ↔
      Integrable (fun u : ℝ => Real.exp (s.re * u) • f (Real.exp u)) := by
  rw [mellinConvergent_iff_integrable_exp]
  simp_rw [exp_complex_readout]
  have h := VectorFourier.fourierIntegral_convergent_iff
    (E := E) (e := Real.probChar) (μ := volume)
    (L := LinearMap.mul ℝ ℝ)
    Real.continuous_probChar (by
      change Continuous (fun p : ℝ × ℝ => p.1 * p.2)
      exact continuous_fst.mul continuous_snd)
    (f := fun u : ℝ => Real.exp (s.re * u) • f (Real.exp u)) (-s.im)
  simpa [mul_comm] using h

/-- The precise convergence condition for the negative angular frequency convention. -/
theorem mellinConvergent_line_iff_integrable_log
    (f : ℝ → E) (c ω : ℝ) :
    MellinConvergent f ((c : ℂ) - (ω : ℂ) * Complex.I) ↔
      Integrable (fun u : ℝ => Real.exp (c * u) • f (Real.exp u)) := by
  simpa using mellinConvergent_iff_integrable_log f
    ((c : ℂ) - (ω : ℂ) * Complex.I)


end MellinReadoutConvergence


namespace MellinFourier

/-- The analytic domain of the requested readout identity. -/
theorem mellinConvergent_iff_logPull_integrable
    (c omega : ℝ) (f : ℝ → ℂ) :
    MellinConvergent f (spectralParameter c omega) ↔
      Integrable (logPull c f) := by
  exact MellinReadoutConvergence.mellinConvergent_line_iff_integrable_log f c omega

/-- An integrable weighted log signal yields a convergent Mellin integral with
    the stated unnormalized Fourier value. -/
theorem hasMellin_of_integrable_logPull
    (c omega : ℝ) (f : ℝ → ℂ) (hf : Integrable (logPull c f)) :
    HasMellin f (spectralParameter c omega)
      (Real.fourierIntegral (logPull c f) (omega / (2 * Real.pi))) := by
  exact hasMellin_fourier_value c omega f
    ((mellinConvergent_iff_logPull_integrable c omega f).2 hf)

end MellinFourier
