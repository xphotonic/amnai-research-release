import RHProof.Network
import RHProof.Obligations
import Mathlib.Analysis.SpecialFunctions.Bernstein
import Mathlib.MeasureTheory.Integral.RieszMarkovKakutani.Real

/- SPECIFICATIONS ONLY. Every declaration below is a proposition (a type),
   not a proof inhabiting that type. No new mathematical theorem is declared. -/
noncomputable section
open MeasureTheory RHProof
namespace RHProtocols

def HausdorffGoal : Prop := HausdorffRealizationObligation
def DifferentialIdentityGoal : Prop := FullDifferentialIdentityObligation
def GeneratingIdentityGoal : Prop := BivariateSeriesIdentityObligation
def MixedDerivativeGoal : Prop := MixedDerivativeIdentityObligation
def StieltjesDerivativeGoal : Prop := StieltjesMomentDerivativeObligation

def GeneratingSummabilityGoal : Prop :=
  ∀ (q : ℝ → ℝ) (c : ℝ), 0 < c → AnalyticAt ℝ q c →
    ∃ eps : ℝ, 0 < eps ∧ ∀ u v : ℝ, |u| < eps → |v| < eps →
      Summable (fun kr : ℕ × ℕ =>
        ((kr.1 + kr.2).choose kr.1 : ℝ) *
          hausdorff (momentJet q c) kr.1 kr.2 * u ^ kr.1 * v ^ kr.2)

def XiRealJetGoal : Prop :=
  ∀ c : ℝ, 0 < c → G c ≠ 0 →
    AnalyticAt ℝ qPlus c ∧ XiRealComplexJetObligation c

def XiAnchorGoal : Prop := G (1 : ℂ) ≠ 0
def XiAllRankGoal : Prop := XiAllRankObligation 1

def RealizedXiMomentsToJetsGoal : Prop :=
  ∀ (mu : Measure UnitInterval) (c : ℝ), 0 < c → G c ≠ 0 →
    Realizes (momentJet qPlus c) mu → XiJetInput mu c

def AllRankXiToSupportGoal : Prop :=
  ∀ c : ℝ, 0 < c → G c ≠ 0 → AllRank (momentJet qPlus c) → ZerosOnCut G

end RHProtocols

#check RHProtocols.HausdorffGoal
#check RHProtocols.GeneratingSummabilityGoal
#check RHProtocols.XiRealJetGoal
#check RHProtocols.RealizedXiMomentsToJetsGoal
#check RHProtocols.AllRankXiToSupportGoal
#check bernsteinPolynomial.sum
#check bernsteinApproximation_uniform
#check RealRMK.rieszMeasure
#check RealRMK.integral_rieszMeasure
#check RHProof.Xi_conditional_localization
