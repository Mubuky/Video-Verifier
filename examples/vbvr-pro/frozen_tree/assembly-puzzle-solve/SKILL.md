---
name: assembly-puzzle-solve
description: "A spatial puzzle solved by moving or rotating pieces (candidate checking, placement into gaps or outlines, tile sliding, in-tile rotation) with visible intermediate steps and an exact final configuration."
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
- Reconstruct the goal from the first frame (dashed outline, gap with flank heights, arrow-marked spot, connectivity, or stated layout), then verify each move is legal and the final configuration matches exactly.
- Only the specified pieces may move; diff the first frame against the final frame outside the pieces to catch added, moved, or restyled content.

## Choose a matching task
Read at most one matching file below in full. Match both the rules and how the answer is delivered. If no leaf fits, use the prompt and shared checks above.

- [Check each candidate in order with a gap-aligned preview and a pass or fail mark, then animate the matching piece into the gap](checks/01.md)
- [Move the callout piece along one visible path to the arrow-marked outline and snap it into place](checks/02.md)
- [Insert waiting pieces into gaps one at a time, each at the gap where its height best matches the flanks](checks/03.md)
- [Rotate the pieces in their fixed tiles simultaneously until all segments link into one continuous path](checks/04.md)
- [Slide one tile per move to the goal layout in exactly the prompted move count](checks/05.md)
