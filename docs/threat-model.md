# Threat model

The scanned code is untrusted. Someone may write a file to attack the scanner or its model.

| Threat | Defense | Test |
|---|---|---|
| A comment tells the model to ignore findings | Models cannot add or remove findings. File text is marked as untrusted | `test_tool_loop.py` |
| File text closes the untrusted section early | Closing tags are escaped | `test_tool_loop.py` |
| A model "fixes" a finding by silencing or deleting it | The rescan rejects new exceptions and lost resources | `test_fixes.py` |
| A model invents a control | Quotes are compared with the catalog | `test_verify.py` |
| Secrets reach a model provider | Redaction before each request. Findings never contain the value | `test_redact.py` |
| A path or symlink leaves the workspace | Paths are resolved, then checked. Scans do not follow symlinks | `test_api.py`, `test_discovery.py` |
| Someone approves their own change | The API requires a second approver | `test_policy.py` |
| Code changes between scan and approval | The branch is refused if a file differs from what was scanned | `test_publish.py` |
| The audit log is edited | Entries are hash-chained | `test_audit.py` |

## Known gaps

- Redaction uses patterns, so an unusual secret can get through. Use offline mode or a
  self-hosted model for code that must not leave your network.
- Someone who can rewrite the whole audit file can rebuild the chain. Ship entries elsewhere.
- The CLI trusts the local user and allows self-approval. Use the API for separation of duties.
- Any API user can read any run. There is no separation between teams.
- Tokens do not expire. Put the API behind your identity provider for real use.
- `runs.db` and `report.md` contain scanned code. Encrypt that volume.
