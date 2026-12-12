# AI development log · Codex

The project used Codex as the coding assistant. This summary covers the instructions that shaped the implementation. The complete conversation stays private.

## Five useful requests from the development conversation

The following are paraphrases of instructions in the conversation, including parts of the supplied implementation prompt.

1. **Use the eight-page assessment as the main specification.** This clarified the original email and meeting requirements and kept the submission limits visible.
2. **Preserve the repository and finish the work already started.** The implementation retained the initial checklist and extended the existing retrieval and storage code.
3. **Make both client applications call the knowledge API.** Request identifiers let a test prove both handoffs across HTTP.
4. **Test the twenty-approval boundary and resets.** This led to tests for duplicate delivery, simultaneous approval, edits, category eligibility and optional simulation.
5. **Push and verify the actual public application.** Remote tree verification and a browser run checked more than the local build.

## A correction and an outstanding candidate decision

The candidate rejected an earlier generic implementation prompt as too basic and asked for a more advanced version. The subsequent request emphasized the actual PDF and public deployment.

During engineering, the first test of a reviewed answer exposed an intent-routing bug. A question beginning with “Do we” missed the how-to path. The classifier was corrected and the integration test passed.

That engineering correction was made by Codex. The candidate should record a specific code or design suggestion they personally rejected, together with their reasoning, if required by the reviewer. No such code rejection has been attributed to them. Keep the complete original conversation available privately.
