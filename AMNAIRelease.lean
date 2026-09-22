import Mathlib.Data.Nat.Basic
import Mathlib.Tactic.NormNum

set_option maxHeartbeats 100000
set_option maxRecDepth 512

/--
Fixed public verification artifact for AMNAI Research Release 0.2.

Scope: the encoded natural-number statement below only. This file does not
represent a proof of any open research problem or a verification of data beyond
the statement in this source file.
-/
theorem amnai_target (a b : Nat) : a + b = b + a := by
  exact Nat.add_comm a b

#print axioms amnai_target
