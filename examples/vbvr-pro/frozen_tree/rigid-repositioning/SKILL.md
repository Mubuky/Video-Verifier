---
name: rigid-repositioning
description: "Static-scene objects or markers translate or rotate to a specified or computed final layout (matched targets, sorted row, alignment, converging pair); no cell-stepping agent or physics, all else unchanged."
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
- Track each mover's center per frame (bounding-box center for asymmetric shapes); verify the path constraints (straight, monotonic, rotate-then-translate) and simultaneous start and end.
- Verify each final pose against its destination (dashed outline, same-color marker, fixed offset, alignment, sorted row, or common point), then diff non-mover regions for invariance.

## Choose a matching task
Read at most one matching file below in full. Match both the rules and how the answer is delivered. If no leaf fits, use the prompt and shared checks above.

- [In-place rotate, then slide right into dashed target, Objects translate to same-color star markers, Bordered object slides horizontally to align below red-star object](checks/01.md)
- [Simultaneous K-cell grid translation of all blocks](checks/02.md)
- [A set of shapes is rearranged into a single row computed by a sort rule (grouping first, then size order)](checks/03.md)
- [Only a marker or attention box moves between two stationary objects, ending around the other one](checks/04.md)
- [Two objects move to a common point per the specified relationship (concentric at image center, or one merged ball with the prompted color blend)](checks/05.md)
- [An occluding mask slides monotonically off-frame, temporarily hiding the object row](checks/06.md)
