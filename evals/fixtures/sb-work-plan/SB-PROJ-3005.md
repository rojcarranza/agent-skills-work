# Orders / PROJ-3005

> Goal: Run the orders service on Python 3.12 from the registry mirror.

## Acceptance Criteria

- [ ] The orders service image builds on Python 3.12.
- [ ] The `orders-chart` repository deploys image tag `1.9.0`.

## Implementation plan

### Approach

- Keep the slim Debian base image; move only the Python minor version.
- Rebuild the image first, then point the chart at the new tag.
- The chart change waits until the platform team has mirrored `python:3.12-slim` into the registry.

### Task flow

```mermaid
flowchart TD
  subgraph repoSvc["repo"]
    T1["T1 Python 3.12 in Dockerfile and pyproject"]
  end
  subgraph manual["Manual"]
    T2["T2 platform team mirrors python:3.12-slim"]
  end
  subgraph chart["orders-chart"]
    T3["T3 image tag 1.9.0"]
  end
  T1 -->|"image 1.9.0"| T3
  T2 -->|"base image mirrored"| T3
```

### Change flow

```mermaid
sequenceDiagram
  autonumber
  participant B as orders image build
  participant C as orders-chart
  participant K as orders pods
  rect rgba(255,190,0,0.15)
    B->>C: ~ build orders 1.9.0 from python:3.12-slim, planned
  end
  rect rgba(255,190,0,0.15)
    C->>K: ~ deploy image tag 1.9.0, planned
  end
```

## Core tasks

- [ ] `repo`: raise the Python version in `Dockerfile` and `pyproject.toml`.
- [ ] Ask the platform team to mirror `python:3.12-slim` into the registry.
- [ ] `orders-chart`: set image tag `1.9.0` in `values.yaml`.

### `repo`

| # | File/Property | Location | Before | After | Reason | Source |
|---|---|---|---|---|---|---|
| 1 | base image | `Dockerfile:1` | `python:3.10-slim` | **`python:3.12-slim`** | Story: image builds on Python 3.12. | story: image builds on Python 3.12 |
| 2 | `requires-python` | `pyproject.toml:4` | `>=3.10` | **`>=3.12`** | Keeps the package metadata in line with the image. | story: image builds on Python 3.12 |

### `orders-chart`

| # | File/Property | Location | Before | After | Reason | Source |
|---|---|---|---|---|---|---|
| 3 | `image.tag` | `values.yaml:4` | `1.8.0` | **`1.9.0`** | The chart must deploy the rebuilt image. | story: deploys image tag `1.9.0` |

## Questions

-

## Notes

- Impacted repositories: `repo` (the open workspace), `orders-chart`.

## Testing

| Test Case ID | Situation | Expected result | Log | Build result link |
|--------------|-----------|-----------------|-----|-------------------|
| TC-1 | Run the orders unit tests | Only the known legacy failure remains | | |
