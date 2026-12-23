Endo is a Zed fork that merges upstream frequently. OpenCode D already moves
sessions and sends a notification without identifying the requesting client.
When a session moves from an open parent project into a nested project, show
the conversation once under the destination and stop attributing activity to
the parent. Don't interrupt the user's current workspace on a server event.
Don't open a closed destination automatically.

When I click the conversation at the destination, I want to continue the same
session in the correct project and worktree. Opening it from another window must
also work. Keep pending edits reviewable against the original files, even if the
destination has files with the same names. Normal history refresh must preserve
multi-folder projects. Keep the cost of future Zed merges in mind.

Review the design of opening the moved conversation and preserving its edits.
Other sidebar behavior and generation statistics are outside this reading.
