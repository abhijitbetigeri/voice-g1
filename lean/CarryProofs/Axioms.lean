/-
Prints what each headline theorem ultimately rests on. The check script (cloud/lean_check.sh)
runs this file and fails unless every line names only Lean's three standard foundations:
`propext`, `Classical.choice` and `Quot.sound`.
-/
import CarryProofs.LoadSharing
import CarryProofs.Integrator
import CarryProofs.LiftGate
import CarryProofs.Roll
import CarryProofs.Envelope
import CarryProofs.ExecCorrect

-- Target 1: load sharing
#print axioms Carry.hands_sum_to_weight
#print axioms Carry.hands_sum_near_weight
#print axioms Carry.hands_sum_to_58_86_N
#print axioms Carry.lever_rule
#print axioms Carry.equal_split
#print axioms Carry.equal_split_29_43_N
#print axioms Carry.geometry_split_bound
#print axioms Carry.geometry_split_12_mm
#print axioms Carry.geometry_split_50_mm
#print axioms Carry.own_hand_shift_bound
#print axioms Carry.spring_share
#print axioms Carry.trim_shift
#print axioms Carry.trim_sign
#print axioms Carry.trim_shift_bound
#print axioms Carry.trim_shift_37_5_N
#print axioms Carry.trim_bound_exceeds_half_weight
#print axioms Carry.opposite_trims_exceed_gate_band
#print axioms Carry.hand_force_change_le
#print axioms Carry.hand_force_change_37_5_N
#print axioms Carry.lifting_both_hands_shifts_load
#print axioms Carry.shift_bounded

-- Target 2: the integrator
#print axioms Carry.integrate_bounded
#print axioms Carry.integral_bounded
#print axioms Carry.integral_leak
#print axioms Carry.codeIntegrate_bounded
#print axioms Carry.codeIntegral_bounded
#print axioms Carry.forward_integral_term
#print axioms Carry.lateral_integral_term
#print axioms Carry.yaw_integral_term
#print axioms Carry.forward_integral_after_1_s_outside
#print axioms Carry.cmdForward_bounds
#print axioms Carry.cmdForward_abs_le
#print axioms Carry.cmdLateral_abs_le
#print axioms Carry.cmdYaw_abs_le
#print axioms Carry.forward_integral_alone_saturates

-- Target 3: the lift check without its roll test
#print axioms Carry.slope_lt_of_tilt
#print axioms Carry.centre_line_clearance
#print axioms Carry.lift_gate_clearance
#print axioms Carry.gate_margin
#print axioms Carry.lift_gate_ends_clear
#print axioms Carry.lift_gate_ends_above_rack_top
#print axioms Carry.lift_gate_bar_clear
#print axioms Carry.lift_gate_bar_clear_no_roll
#print axioms Carry.gate_share
#print axioms Carry.lift_gate_loads
#print axioms Carry.goodTime_run
#print axioms Carry.gate_held_30_ticks
#print axioms Carry.lift_gate_sound
#print axioms Carry.old_gate_passed_with_corner_below_rack

-- Target 3, continued: the lift check with its roll test
#print axioms Carry.LEVEL_near_degrees
#print axioms Carry.ROLL_near_degrees
#print axioms Carry.abs_le_abs_atan2
#print axioms Carry.roll_term_lt
#print axioms Carry.check_margin
#print axioms Carry.lift_check_lowest_corner
#print axioms Carry.lift_check_bar_clear
#print axioms Carry.lift_check_corners_clear
#print axioms Carry.check_excludes_corner_below_rack
#print axioms Carry.old_pose_fails_the_check
#print axioms Carry.lift_check_sound

-- Target 4: the envelope (assume-guarantee form)
#print axioms Carry.force_sum_guarantee
#print axioms Carry.split_guarantee
#print axioms Carry.split_guarantee_static
#print axioms Carry.split_guarantee_weight
#print axioms Carry.trim_split_guarantee
#print axioms Carry.clearance_guarantee
#print axioms Carry.clearance_guarantee_angles
#print axioms Carry.trim_split_guarantee_project
#print axioms Carry.clearance_guarantee_project

-- Target 5: the runnable twins are the real-number definitions on rational inputs
#print axioms CarryExec.clip_cast
#print axioms CarryExec.integrate_cast
#print axioms CarryExec.integrateForward_cast
#print axioms CarryExec.integrateLateral_cast
#print axioms CarryExec.integrateYaw_cast
#print axioms CarryExec.cmdForward_cast
#print axioms CarryExec.cmdLateral_cast
#print axioms CarryExec.cmdYaw_cast
#print axioms CarryExec.share_cast
#print axioms CarryExec.shiftStep_cast
#print axioms CarryExec.goodStep_cast
#print axioms CarryExec.clearOk_iff
#print axioms CarryExec.levelOk_iff
#print axioms CarryExec.shareOk_iff
#print axioms CarryExec.evenOk_iff
#print axioms CarryExec.steadyOk_iff
