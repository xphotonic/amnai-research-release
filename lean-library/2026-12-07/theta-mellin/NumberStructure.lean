import Mathlib

/-!
# Number structure: exact quotient, residual, and normalized cost
The integer structure is exact. Ball arithmetic is a separate certificate layer.
No global acceleration, prime-isomorphism or RH theorem is claimed.
-/
namespace AMNAI.NumberStructure

def quotient (N d : ℕ) : ℕ := N / d

def remainder (N d : ℕ) : ℕ := N % d

def signedError (N d : ℕ) : ℤ := (N : ℤ) - (d : ℤ) * (quotient N d : ℤ)

def Q (N d : ℕ) : ℚ := ((remainder N d : ℕ) : ℚ) ^ 2 / (N : ℚ) ^ 2

theorem quotient_remainder_identity (N d : ℕ) :
    remainder N d + d * quotient N d = N := by
  simpa [remainder, quotient] using (Nat.mod_add_div N d)

theorem remainder_zero_iff_dvd (N d : ℕ) :
    remainder N d = 0 ↔ d ∣ N := by
  simp [remainder, Nat.dvd_iff_mod_eq_zero]

theorem signedError_eq_remainder (N d : ℕ) :
    signedError N d = (remainder N d : ℤ) := by
  have h : ((remainder N d : ℕ) : ℤ) + (d : ℤ) * (quotient N d : ℤ) = (N : ℤ) := by
    exact_mod_cast quotient_remainder_identity N d
  unfold signedError
  linear_combination -h

theorem Q_nonneg (N d : ℕ) : 0 ≤ Q N d := by
  unfold Q
  positivity

theorem Q_zero_iff_dvd (N d : ℕ) (hN : N ≠ 0) :
    Q N d = 0 ↔ d ∣ N := by
  simp [Q, remainder, Nat.dvd_iff_mod_eq_zero, hN]

example : Q 21 7 = 0 := by norm_num [Q, remainder]
example : Q 21 5 ≠ 0 := by norm_num [Q, remainder]

end AMNAI.NumberStructure
