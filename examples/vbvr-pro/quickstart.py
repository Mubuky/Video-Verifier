"""Minimal Python quickstart: verify one video with CodexHarness and the frozen VBVR-Pro skill tree."""

from pathlib import Path

from agentveri import CodexConfig, CodexHarness, VideoVerifier

TREE = Path(__file__).resolve().parent / "frozen_tree"

# Reads VIDEO_VERIFIER_MODEL (or AGENTVERI_MODEL) and optional BASE_URL / OPENAI_API_KEY from env.
harness = CodexHarness(CodexConfig.from_env())
verifier = VideoVerifier(harness, tree=TREE, binary=True)

result = verifier.verify(
    Path("path/to/candidate.mp4"),
    "Move each colored shape along a straight path onto its matching star and hold still.",
)
print(f"judgment={result.judgment} reward={result.reward}")
for note in result.evidence:
    print(" -", note)
