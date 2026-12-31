---
name: sequence-choice-circle
description: "Top row of same-shape, same-color shapes whose sizes follow a pattern, above a row of choice cards; derive the continuation and answer by drawing one red circle around the correct card, nothing else changing."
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
- Measure each sequence shape's size in the first frame to derive the expected next size; exactly one card must match shape, color, and that size.
- The red ring must appear progressively, end centered on the chosen card, persist to the last frame, and be the only first-versus-final difference.

## Choose a matching task
Read at most one matching file below in full. Match both the rules and how the answer is delivered. If no leaf fits, use the prompt and shared checks above.

- [Sizes grow by a constant step; circle the card matching shape, color, and next size](checks/01.md)
- [Sizes alternate between large and small; circle the card with the next alternating size](checks/02.md)
