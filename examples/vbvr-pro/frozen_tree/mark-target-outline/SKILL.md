---
name: mark-target-outline
description: "Static scene; identify the object(s) meeting the prompt's predicate and answer by drawing a colored outline, ring, or box around exactly those objects, held to the final frame."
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
- Derive the target(s) from the first frame before judging: unique color, chart extreme, named room type, or the prompted shape within a named region.
- The mark must wrap only the target(s), in the prompted color, and persist; diff first and final frames with the mark color masked to confirm nothing else changed.

## Choose a matching task
Read at most one matching file below in full. Match both the rules and how the answer is delivered. If no leaf fits, use the prompt and shared checks above.

- [Ring or outline every object matching the prompted shape or class, possibly restricted to a named region; one mark per match and none elsewhere](checks/01.md)
- [Outline the single target defined by uniqueness, extreme value, or named type (unique-color shape, max bar, named room)](checks/02.md)
