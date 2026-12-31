---
name: physics-process-simulation
description: "A physical or rule-based process unfolds over time (bounces, ray optics, cascading falls, absorption, rolling, ticking devices, liquid settling, camera orbit); verify the dynamics and the exact final state."
---

The current prompt controls the verdict. Each task guide can omit requirements
or describe just one way of meeting them. Use the following advice only where it fits.
1. Derive the answer and allowed changes from input/prompt.txt and input/first_frame.png.
   Solve the instance independently. Identify the objects, targets, labels and constraints.
   For each required action, determine the visible evidence that would distinguish it from
   a shortcut with a similar final image.
2. Check the delivered result, including its location, identity and persistence. Inspect a tight
   crop alongside the original when needed. Use contours, area and color rather than a bounding
   box alone. Distinguish real changes from compression noise.
3. Use python tools/observe.py and view_image, or analyze frames in Python. If the task asks to
   show actions in order, locate each transition in time. A simultaneous reveal proves only
   the result. If only the result is specified, allow any process consistent with the task.
   Compare untouched regions throughout. Revisit ambiguous changes at full resolution.
4. Check every explicit constraint against frame evidence. Accept alternative solutions that
   satisfy the prompt. Cite the frames and the actual discrepancy when rejecting.

## Evidence to check
- Recompute the expected dynamics from the prompt's parameters (counts, angles, tick rules, levels, azimuths), then verify per-frame event order and monotonicity and the exact held final state.
- A no-motion video fails whenever the initial state is not already the required final state; the late frames must be stable.

## Choose a matching task
Read at most one matching file below in full. Match both the rules and how the answer is delivered. If no leaf fits, use the prompt and shared checks above.

- [A ball bounces exactly the prompted number of times elastically off the walls and rests at the final wall](checks/01.md)
- [Construct the outgoing ray at an interface (refraction or reflection) at the law's angle, extend it to the image boundary, and remove the angle annotation](checks/02.md)
- [A pushed domino cascade falls one at a time in chain order and ends static with every domino fallen](checks/03.md)
- [A domino cascade stops at a visibly wider gap; verify the ordered falls and the last fallen position](checks/04.md)
- [An absorbing agent consumes only strictly smaller targets, one at a time, growing after each, until all targets are gone](checks/05.md)
- [A ball rolls along a segmented platform path in order and comes to rest on the final platform](checks/06.md)
- [Traffic lights with countdowns tick per simulated second to the recomputed final colors and digits](checks/07.md)
- [A clock's hands advance whole hours clockwise to the recomputed time and hold](checks/08.md)
- [Connected-vessel liquid levels settle to the mean of the initial levels, conserving total volume](checks/09.md)
- [The camera orbits a fixed sculpture across the given azimuth span at constant elevation](checks/10.md)
