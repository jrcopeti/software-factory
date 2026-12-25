# Brief additions

### README.md
- round 1: The header link reads 'Archive (<n>)' on the board, with n the count of archived jobs, and 'Board' in the archive, which links back to /dashboard.html.
- round 1: Each archived card shows 'ended <local date>' in its meta line and an icon button named 'Unarchive <job id>'.
- round 1: A failed archive or unarchive request shows the server's error text, or 'HTTP <status>' when it has none, on the header status line in red until the next archive or unarchive request.
- round 2: When an archive or unarchive request starts, the status line drops any earlier error at once and shows '<archive|unarchive> <job id>…' until the answer or the next refresh.
