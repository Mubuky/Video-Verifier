---
name: grid-agent-path
description: "An agent steps cell by cell on a grid or node by node on a directed graph; verify its route against the objective (shortest path, ordered waypoints, max cost, key then door), all else unchanged."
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
- Snap the agent's center to cells or nodes each frame, collapse repeats, and test order, adjacency, and objective (BFS distance, waypoint order, cost sum, key before door) against the first frame's layout.
- Pixel-diff frames with the agent masked to prove nothing else moved; a static video fails unless the start already satisfies the goal.

## Choose a matching task
Read at most one matching file below in full. Match both the rules and how the answer is delivered. If no leaf fits, use the prompt and shared checks above.

- [Shortest legal path from start cell to end cell in unit orthogonal steps; move count must equal the BFS distance](checks/01.md)
- [Visit numbered or colored waypoints in ascending or listed order, then reach the end cell, with the shortest steps per segment](checks/02.md)
- [Route that maximizes the sum of collected cell costs; any optimal route passes](checks/03.md)
- [Maze walk: collect the named color key (it disappears on arrival), then end on the matching door cell](checks/04.md)
- [Directed graph: hop only along arrowed edges from the green node to the red node in the minimum number of hops](checks/05.md)
