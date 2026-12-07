import Mathlib

/-!
# Theta–Mellin: algebraic zero criterion

The ACTUAL completed xi comes from completedRiemannZeta₀.
The (C,S) residual model is algebraic; its link to the theta--Mellin
integral is NOT proven here. No RH claim is made.
-/
namespace ThetaMellinZeroCriterion
noncomputable section

def xi (s : ℂ) : ℂ :=
  (1 + s * (s - 1) * completedRiemannZeta₀ s) / 2

theorem xi_at_zero : xi 0 = 1 / 2 := by
  simp [xi]

theorem xi_at_one : xi 1 = 1 / 2 := by
  simp [xi]

theorem xi_reflection (s : ℂ) : xi (1 - s) = xi s := by
  unfold xi
  rw [completedRiemannZeta₀_one_sub]
  ring

theorem xi_reflects_zeros (s : ℂ) (h : xi s = 0) :
    xi (1 - s) = 0 := by
  rw [xi_reflection]
  exact h

def a (δ t : ℝ) : ℝ := δ ^ 2 - t ^ 2 - (1 / 4 : ℝ)
def b (δ t : ℝ) : ℝ := 2 * δ * t

def reResidual (δ t C S : ℝ) : ℝ :=
  1 + a δ t * C - b δ t * S

def imResidual (δ t C S : ℝ) : ℝ :=
  a δ t * S + b δ t * C

def xiModel (δ t C S : ℝ) : ℂ :=
  ⟨reResidual δ t C S / 2, imResidual δ t C S / 2⟩

theorem xiModel_zero_iff (δ t C S : ℝ) :
    xiModel δ t C S = 0 ↔
      reResidual δ t C S = 0 ∧ imResidual δ t C S = 0 := by
  constructor
  · intro h
    have hr : reResidual δ t C S / 2 = 0 := by
      have h' := congrArg Complex.re h
      simpa [xiModel] using h'
    have hi : imResidual δ t C S / 2 = 0 := by
      have h' := congrArg Complex.im h
      simpa [xiModel] using h'
    constructor <;> linarith
  · rintro ⟨hr, hi⟩
    apply Complex.ext
    · simp [xiModel, hr]
    · simp [xiModel, hi]

def energy (δ t C S : ℝ) : ℝ :=
  (reResidual δ t C S) ^ 2 + (imResidual δ t C S) ^ 2

theorem energy_nonneg (δ t C S : ℝ) : 0 ≤ energy δ t C S := by
  unfold energy
  positivity

theorem energy_zero_iff (δ t C S : ℝ) :
    energy δ t C S = 0 ↔
      reResidual δ t C S = 0 ∧ imResidual δ t C S = 0 := by
  constructor
  · intro h
    dsimp [energy] at h
    constructor
    · nlinarith [sq_nonneg (imResidual δ t C S)]
    · nlinarith [sq_nonneg (reResidual δ t C S)]
  · rintro ⟨hr, hi⟩
    simp [energy, hr, hi]

theorem xiModel_zero_iff_energy_zero (δ t C S : ℝ) :
    xiModel δ t C S = 0 ↔ energy δ t C S = 0 := by
  exact (xiModel_zero_iff δ t C S).trans (energy_zero_iff δ t C S).symm

theorem xiModel_on_critical_line (t C : ℝ) :
    xiModel 0 t C 0 = 0 ↔ (t ^ 2 + (1 / 4 : ℝ)) * C = 1 := by
  constructor
  · intro h
    have hr := (xiModel_zero_iff 0 t C 0).mp h |>.1
    simp [reResidual, a, b] at hr
    nlinarith
  · intro h
    apply (xiModel_zero_iff 0 t C 0).mpr
    constructor
    · simp [reResidual, a, b]
      nlinarith
    · simp [imResidual, a, b]

theorem actual_xi_zero_iff_system
    (s : ℂ) (δ t C S : ℝ)
    (hRepresentation : xi s = xiModel δ t C S) :
    xi s = 0 ↔
      reResidual δ t C S = 0 ∧ imResidual δ t C S = 0 := by
  rw [hRepresentation]
  exact xiModel_zero_iff δ t C S

theorem actual_xi_ne_zero_of_positive_energy
    (s : ℂ) (δ t C S : ℝ)
    (hRepresentation : xi s = xiModel δ t C S)
    (hPositive : 0 < energy δ t C S) :
    xi s ≠ 0 := by
  intro hZero
  have hModel : xiModel δ t C S = 0 := by
    rw [hRepresentation] at hZero
    exact hZero
  have hEnergy := (xiModel_zero_iff_energy_zero δ t C S).mp hModel
  linarith

def criticalMirror (s : ℂ) : ℂ := ⟨1 - s.re, s.im⟩

theorem criticalMirror_re (s : ℂ) : (criticalMirror s).re = 1 - s.re := rfl
theorem criticalMirror_im (s : ℂ) : (criticalMirror s).im = s.im := rfl

theorem criticalMirror_involutive (s : ℂ) :
    criticalMirror (criticalMirror s) = s := by
  apply Complex.ext
  · change 1 - (1 - s.re) = s.re
    ring
  · rfl

theorem criticalMirror_fixed_iff (s : ℂ) :
    criticalMirror s = s ↔ s.re = (1 / 2 : ℝ) := by
  constructor
  · intro h
    have hr : 1 - s.re = s.re := by
      have h' := congrArg Complex.re h
      simpa [criticalMirror] using h'
    linarith
  · intro h
    apply Complex.ext
    · simp only [criticalMirror_re]
      linarith
    · rfl

theorem unique_zero_in_mirror_invariant_region
    (F : ℂ → ℂ) (D : Set ℂ) (s : ℂ)
    (hIn : s ∈ D)
    (hZero : F s = 0)
    (hRegion : ∀ z, z ∈ D → criticalMirror z ∈ D)
    (hMirroredZero : ∀ z, F z = 0 → F (criticalMirror z) = 0)
    (hUnique : ∀ z, z ∈ D → F z = 0 → z = s) :
    s.re = (1 / 2 : ℝ) := by
  apply (criticalMirror_fixed_iff s).mp
  exact hUnique (criticalMirror s) (hRegion s hIn) (hMirroredZero s hZero)

theorem energy_pos_iff_xiModel_ne_zero (δ t C S : ℝ) :
    0 < energy δ t C S ↔ xiModel δ t C S ≠ 0 := by
  constructor
  · intro hE hZ
    have hz := (xiModel_zero_iff_energy_zero δ t C S).mp hZ
    linarith
  · intro hNZ
    have hNot : energy δ t C S ≠ 0 := by
      intro he
      exact hNZ ((xiModel_zero_iff_energy_zero δ t C S).mpr he)
    rcases lt_or_eq_of_le (energy_nonneg δ t C S) with hPos | hEq
    · exact hPos
    · exact False.elim (hNot hEq.symm)

end
end ThetaMellinZeroCriterion
