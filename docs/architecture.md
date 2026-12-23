# Architecture

```mermaid
flowchart LR
  code[Terraform, Kubernetes, Dockerfiles] --> scan
  subgraph run [Run graph]
    scan[Scan<br/>40 rules] -->|one branch per rule| rule
    subgraph rule [Rule graph]
      retrieve[Retrieve controls] --> assess[Assess]
      assess --> verify[Verify citations]
      verify -->|citation failed, up to 3 tries| assess
    end
    rule --> fix[Draft fixes<br/>rescan each one]
    fix --> approval{{Wait for a person}}
    approval -->|approved| publish[Files, branch or draft PR]
  end
  nist[(NIST 800-53 Rev. 5)] --> retrieve
```

## Which parts use a model

| Step | Model? | Why |
|---|---|---|
| Find problems | No | The same code must always give the same findings |
| Rank controls | No | BM25 and vectors, optionally with hosted embeddings |
| Choose and explain controls | Optional | Needs judgment. Offline mode cites the top three |
| Check citations | No | A model must not grade its own evidence |
| Draft common fixes | No | 19 rules have one well-known fix |
| Draft other fixes | Optional | Must pass the same rescan as a template |
| Approve | No | A person decides |

## Retrieval

1. Split each control into a statement chunk and a guidance chunk, both with the title.
2. Rank with BM25 and with vectors, for the question and for its translation into NIST terms.
3. Join the rankings with reciprocal rank fusion.
4. Rerank: lift a control whose enhancements matched, and favor controls in a baseline.

The default vectors come from latent semantic analysis fitted on the catalog, so nothing has to be
downloaded. `GatewayEmbedder` and `PgVectorStore` can replace either half. They are library classes
today: the CLI and API always use the default retriever.

## State

A run is a LangGraph thread saved in SQLite, so it can wait days for approval and survive a
restart. This limits the API to one replica. LangGraph's PostgreSQL checkpointer is the next step
for more.
