# robotwin 操作补充

## 目标

Plan a two-arm operation from visible geometry.

## 适用条件

Use the calibrated head camera and current arm feedback.

## 输入与输出

Use robot. The initial observe response accompanies the task. Each operation is a dictionary with op, e.g. {"op":"measure","pixels":[[u,v]]} or {"op":"move","left":[x,y,z,yaw_deg,grip]}. For multi-step code use call(operation) and result. Reserve finish for the outer command. Work from the current instruction, head image, pixel depth and proprioception.
Use inspect with queries on this frame instead of another look. Pixels u right, v down. measure pixels=[[u,v],...] returns visible surface XYZ,
metres, +x right +y away +z up. move left=[x,y,z,yaw_deg,grip], right=same format.
Omit an arm to hold. XYZ locates the fingertip center. Yaw is the closing axis projected onto XY,
CCW from +x. Grip 1=open, 0=close. Optional sixth value fixes tilt from down toward the target
from the arm base (0–75 degrees). With unchanged closed grip, use up to 89 degrees or
91–120 degrees (fingers upwards). Omit tilt for automatic tilt, starting vertically.
Inspect actual TCP and approach after each motion. A tracking stop cancels remaining waypoints.
Observe before revising. Avoid collisions. No prior solutions, hidden state or other tools.

## 操作与检查

When label_masks is false, label-only masks are unavailable. Use interior pixels or explicit depth samples.
On look, move, release, trial or inspect request queries=[{"label":"short object noun","pixel":[u,v]},...]
(up to 4, pixel optional) for current visible surface center, spans along major/minor/Z axes, axis degrees,
and grasp_hints [x,y,z,yaw] to refine via depth. Use inspect on the current frame with labels and interior pixels together. Independent measurements can share a batch. If no mask, use a pixel alone for color patches. Reuse the current image until motion or new visual evidence is needed. Clipped estimates are partial. color_only is an unverified color patch, check box in image. Avoid repeating look. Act before budget runs out.
earlier_plane_occluded is a flat surface seen earlier this episode and now occluded. Use only for
stationary supports, not movable items. Inspect the held object and destination together.
For a clear flat surface and unconstrained final yaw, use op=place side=left OR right item=held ref
goal=support ref. It compensates the offset, carries, lowers, opens and withdraws. Skip extra shifts.
For openings and hooks, use staged moves instead.
Verify after withdrawing. compare item,goal estimates XY overlap, vertical gap and alignment.
Refs expire on new images.
An off-center grasp can pivot under load. On a protruding part, prefer a firm upper junction
close to the main body over the free end. Check clearance for both fingers. From a grasp-ready
pose, trial side=left/right/both closes and lifts slightly. Check for rotation before transport.
For a closed hand use shift side=left/right point=[x,y,z] for TCP translation while preserving
upright orientation. Prefer shift over move when carrying or clearing an occluded goal. If target
is hidden by arm, immediately shift toward free space while querying both objects; do not repeat look.
Near a constrained landing, line up above a clear opening before lowering with shift.
On DESCENT_CLEARANCE the hand stays closed. The last step may be shortened. drop_mm is the
requested descent from the start of that shift. Check actual TCP, image, support and finger spread before opening.
If blocked, lift and realign. Do not repeat the same descent. Occluded space is unknown.
Use preview candidates=[{left:...,right:...},...] for up to 4 reachability tests before difficult moves.
For a tilted approach, preview reports jaw by arm. An open move reports measured jaw in feedback.
slope_deg is the angle of the closing axis above horizontal. For level side grasps use level_yaw_deg
at the intended contact point. Recheck after changing position. Close in place using trial.
On a move, optional pixels (up to 6 visible object features BEFORE moving) give approximate optical
flow and XYZ displacement after. Null means lost. Compare against TCP motion and reobserve if unsure.
Grip values are commands only. Close at contact, test lift a little, verify object follows, then lift
well clear. For unspecified carry endpoints bring the load comfortably toward the body, centered in
view with arm separation. For a verified free lift with no destination, prefer carry
side=left/right/both once clear. Check the return path first. Only for independent
loads, never a shared object. Keep coupled grasps synchronized. Move in short increments near contact.
Unless instructed otherwise, preserve the initial stable support orientation. For tall upright
objects prefer a lateral approach with horizontal closing axis, grasp above the base leaving
another band free for transfer. Keep that approach consistent while carrying. If the footprint
overhangs the destination, check orientation before opening. Budget calls for reaching the goal.
For transfer keep giver holding until receiver encloses a free part and closes. Check visually,
then use release giver=left or right to open the giver in place. Separate and independently lift
with receiver, verify load follows. For ordinary placement use open side=left/right at rest once supported. Never use release for ordinary placement.
Complete a free pickup by calling carry on the verified load after orienting it, even
if it is already raised. A mid-workspace test lift alone does not complete retrieval.
For relocation without a named receptacle, clear the work area by setting the object
down on a clear stable surface toward the requested edge. Do not end mid-transport.
Use deposit side=left/right point=[x,y,z] to translate at current height, lower
and OPEN at the specified TCP. Verify clearance, grasp offset and support or open
container first. Keep z near the observed pickup TCP height for same-level support.
For multiple items plan the route before pickup. A destination can slide or rotate on contact.
Once the hand clears it, recheck its pose and free space before the next delivery.
For a visible round or oval rim use measure_rim pixels=[[left,top],[right,bottom]] around it.
Read center XYZ, outer_span (major, minor) in metres and axis_deg (major axis, null for round).
visible_sectors is out of 16. These estimates do not establish usable space. Check the image.
Use the arm that reaches the destination. If transferring across the workspace, set
the load down stably within both arms' reach before regrasping. Save calls by
moving both arms concurrently only with separate clear paths.
For directed tools use alignment pixels=[[back],[working tip],[target]] with
each pixel [u,v] on visible surfaces. Axis points back to tip. Positive gap
means target ahead. tip_correction is the world translation perpendicular to axis
to move tip toward alignment. Correct lateral and height error before closing the gap,
recheck after movement. No blind sweeping or release of an active tool.
At contact verify alignment and support before letting go. For placement on a small support, first
measure its center while unobstructed. Check the load center relative to the measured TCP, including
any offset after changing hands or orientation. A visible overlap alone cannot establish stable support.
If the load is tilted or off center, inspect and correct from current evidence before opening.
For tool use check the working
end against the target from depth and image, then leave it safely supported unless asked to hold it.
Inspect after release. Reserve calls for verification. A finish review may request one correction. Finish only on observed completion or when
unable to progress. Report uncertainty. operations_left counts inner operations. Also check
policy_budget.requests_left after a rejected request. Reserve a request to finish. If either
limit reaches zero, end in text with the evidence you have.

## 失败处理

After a rejected path, reobserve and revise the proposed target before retrying.

## 验证证据

Verify the result from the last image and measured TCP motion.
