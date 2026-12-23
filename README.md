# Compliance Copilot

An agent that checks Terraform, Kubernetes and Dockerfiles, maps each problem to NIST SP 800-53
controls with word-for-word quotes, and drafts fixes that it has verified. Nothing is published
until a person approves it.

It works offline with no API key. Add a model for better control choices and more fixes.

## Try it

Needs Python 3.12 or later.

    git clone <this repository> && cd <folder>
    pip install -e .
    copilot run examples

The report quotes the controls behind each finding:

> **HIGH: Container may run as root (K8S002)**
>
> - **AC-6 Least Privilege**: "Employ the principle of least privilege, allowing only authorized
>   accesses for users (or processes acting on behalf of users)…"
>
> **Before merging:** The container will not start if its image is built to run as root.

Then look at the patch and decide:

    copilot show <run> --patch
    copilot approve <run>

## How it works

1. **Scan.** 40 deterministic rules find problems. A model cannot add or hide a finding.
2. **Retrieve.** Hybrid search with reranking finds candidate controls among 1,014.
3. **Assess.** A LangGraph branch per rule chooses controls, with a tool-calling model or by rank.
4. **Verify.** Code checks every quote against the catalog. Failures go back for another try.
5. **Fix.** Each fix is applied in memory and rescanned. It must remove the finding, add none, and
   keep every resource.
6. **Approve.** The run is saved and waits. Then it writes a patch, a branch or a draft PR.

[Architecture](docs/architecture.md) · [Design decisions](docs/adr) ·
[Threat model](docs/threat-model.md)

## Results

| | Offline mode |
|---|---|
| Right control in the top 5, held-out questions | 25 of 25 |
| First cited control acceptable | 37 of 40 rules |
| All cited controls acceptable | 63% |
| Verified fixes, TerraGoat | 27 of 37 findings |
| Verified fixes, Kubernetes Goat | 117 of 211 findings |

One person wrote the rules, questions and labels, and the sets are small, so treat the first three
rows as optimistic. [Evaluation](docs/evals.md) explains each number and its limits.

## Use a model

| `COPILOT_MODEL` | Needs |
|---|---|
| `offline` | Nothing (default) |
| `anthropic:<model>` | `pip install -e ".[anthropic]"`, `ANTHROPIC_API_KEY` |
| `openai:<model>` | `pip install -e ".[openai]"`, `OPENAI_API_KEY` |
| `bedrock:<model>` | `pip install -e ".[bedrock]"`, AWS credentials |
| `gateway:<model>` | `pip install -e ".[openai]"`, `COPILOT_GATEWAY_URL` for LiteLLM or vLLM |

Excerpts of your code go to the provider, after likely secrets are masked.

## Other ways to use it

**In CI:** `copilot scan . --fail-on high --format sarif > results.sarif`

**From an editor or another agent, over MCP:**

    pip install -e ".[mcp]"
    COPILOT_WORKSPACE=/path/to/code copilot-mcp

**With your own controls:** set `COPILOT_CONTROLS_MCP` to an MCP server with a `search_controls`
tool. Citations must still match the built-in catalog.

**As an API with two-person approval:** create a token for each person, put the entries in
`tokens.json` as a list, then start the stack.

    python -m compliance_copilot.auth ana approver
    docker compose up --build api

**On EKS:** Terraform is in `deploy/terraform`, the Helm chart in `deploy/chart`, and the Argo CD
application in `deploy/argocd`. The cluster, NAT gateway and nodes cost money while they exist.

**Accept an exception:** `# copilot:ignore TF011 rotated by the HSM team`. A reason is required,
and the report lists it.

## Limits

- It checks AWS Terraform, not other clouds, modules or plan output.
- Helm charts must be rendered first: `helm template . > out/chart.yaml`.
- It is a drafting aid. It does not make a system compliant, and an assessor must confirm mappings.

## License

MIT. The control text is from NIST's public OSCAL release.
