# Proposed decision: keep the project boundaries

I would keep the existing division of responsibilities. The server doesn't tell
us who initiated a move, so the notification itself can't navigate. The panel
is the common entry point for opening a conversation. It can be called while
a workspace is already being updated. GPUI has to return those entities before
we can safely visit the other panels. This is the shape I want to retain:

```rust
// Sketch: inside the panel's thread load
cx.defer_in(window, move |panel, window, cx| {
    panel.drop_thread_view_in_other_projects(thread_id, window, cx);
});
```

The destination needs its own project for future commands. The old action log
has its own project and uses it for file operations, including deletion. Reusing
that log could send operations to the wrong worktree. I want the connection to
carry the original paths and review state, including any report still running.

```rust
// Sketch of the contract; names vary by revision
let review = connection.pending_edits(session_id);
let log = ActionLog::new(destination.clone());
restore_original_files(&log, review).await?;
```

This keeps OpenCode-specific bookkeeping away from the workspace and avoids
making every panel caller responsible for cleanup. I think those constraints
justify retaining this structure. Which part of that argument, if any, is
unsupported by the code?
