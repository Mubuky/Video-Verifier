---
name: sequence-term-reveal
description: "Horizontal row of numbers or colored shapes ending in a question mark or an empty cell; compute the next term from the governing pattern and reveal it in the last slot, everything else unchanged."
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
- Recompute the next term from the visible terms using exactly the rule the prompt names; the final frame must show it in the last slot with the placeholder gone.
- Pixel-diff first versus final frame: only the last slot may change, and a video that never replaces the placeholder fails.

## Choose a matching task
Read at most one matching file below in full. Match both the rules and how the answer is delivered. If no leaf fits, use the prompt and shared checks above.

- [Row ends in a question mark or empty cell; reveal the computed next term (numeric pattern or color cycle) and hold it](checks/01.md)
