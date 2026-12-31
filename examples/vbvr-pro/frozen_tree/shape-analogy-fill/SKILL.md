---
name: shape-analogy-fill
description: "Two-row shape analogy ending in one or two ? placeholders; read the transformation from the completed row and fill each placeholder with the transformed bottom-row shape, nothing else changing."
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
- Read which attributes the completed row changes and in what order; each placeholder must show the cumulative edits applied to the bottom shape, otherwise identical.
- Diff every frame against the first outside the placeholders: given shapes, arrows, and background must stay pixel-stable.

## Choose a matching task
Read at most one matching file below in full. Match both the rules and how the answer is delivered. If no leaf fits, use the prompt and shared checks above.

- [Single placeholder: the bottom-right shape adopts the top row's style change (for example, fill to outline)](checks/01.md)
- [Two placeholders: the first shows the first edit only, the second shows both edits (color and size, style and move, or scale and style)](checks/02.md)
