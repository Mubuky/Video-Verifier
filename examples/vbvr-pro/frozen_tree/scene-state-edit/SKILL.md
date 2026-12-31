---
name: scene-state-edit
description: "Static-scene state edits per a rule: counting highlights plus a label, ordered connecting lines, light on-off states, or removing minority colors; objects do not move and everything else stays unchanged."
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
- Compute the target final scene from the first frame and prompt, verify the final frame matches it, and that the required change actually occurred; a no-op passes only if the initial state already equals the target.
- Confine all changes to the prompted edit (highlight, stroke, label, color, or removal); diff against the first frame to catch any moved or extra element.

## Choose a matching task
Read at most one matching file below in full. Match both the rules and how the answer is delivered. If no leaf fits, use the prompt and shared checks above.

- [Highlight each object's border exactly once while counting, then display a centered count label](checks/01.md)
- [Draw straight connecting lines between numbered dots in numeric order, one line at a time](checks/02.md)
- [Set a row of lights to the prompted on-off pattern, with on lights carrying a glow and off lights plain](checks/03.md)
- [The majority color's objects stay put while all other colors vanish in place](checks/04.md)
