# Security

The current supported release series is 0.2.x. Update from 0.1.x for the legacy interoperability correction.

Do not use MCP Compatibility Lab as a sandbox. It launches the local command that you specify with your process privileges. The lab sends discovery/metadata requests, but the server may behave however its implementation chooses. Run only reviewed, trusted binaries under appropriate OS isolation when necessary. Do not run commands from issue comments, unreviewed scripts, or remote package URLs.

Do not share passwords, tokens, private tool listings, proprietary schemas, or raw server logs in public issues. Reports deliberately omit server-controlled strings and credentials. Review diagnostic files before sharing them.

If you discover a vulnerability in this lab, use GitHub's private vulnerability reporting if enabled. If not available, open a minimal issue requesting a private reporting channel without exploit details or secrets. Do not send credentials or real customer data as evidence. A maintainer should coordinate a private reproduction before publishing a fix.
