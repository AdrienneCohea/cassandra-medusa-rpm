# RPM Repository Maintenance with createrepo_c and S3

## Overview

This document covers how to maintain a self-hosted S3-backed RPM repository using `createrepo_c`. The key principle is to **upload RPMs before repodata** so clients never see metadata pointing to packages that don't yet exist in S3.

## Updating the Repository Metadata

When adding new RPM packages, use `--update` to avoid rebuilding all metadata from scratch:

```sh
createrepo_c --update /path/to/repo
```

Useful flags:

| Flag | Purpose |
|------|---------|
| `--update` | Reuse existing metadata, only process new/changed RPMs |
| `--keep-all-metadata` | Preserve extra metadata files (e.g. comps.xml) across updates |
| `--workers N` | Parallel workers for faster processing |

## Syncing to S3

Sync in two stages: RPMs first, then repodata. This ensures clients see consistent metadata that only references packages already present in S3.

```sh
#!/usr/bin/env bash
set -euo pipefail

REPO_DIR=/path/to/repo
S3_BUCKET=s3://your-bucket/repo/

# 1. Sync RPMs (and everything else except repodata)
aws s3 sync "$REPO_DIR" "$S3_BUCKET" \
  --exclude "repodata/*" \
  --delete

# 2. Sync repodata last
aws s3 sync "$REPO_DIR/repodata" "$S3_BUCKET/repodata" \
  --delete
```

The `--delete` flag on the repodata sync removes stale metadata files that `createrepo_c` rotates out on each run (it generates new checksummed filenames each time).

## Full Pipeline

```sh
# Drop new RPM(s) into the repo directory
cp new-package.rpm /path/to/repo/

# Rebuild metadata incrementally
createrepo_c --update /path/to/repo/

# Sync to S3 (RPMs first, repodata last)
aws s3 sync /path/to/repo/ s3://your-bucket/repo/ --exclude "repodata/*" --delete
aws s3 sync /path/to/repo/repodata/ s3://your-bucket/repo/repodata/ --delete
```

## Client Behavior

`dnf`/`yum` clients fetch `repomd.xml` directly from S3 on each `dnf check-update` or package install, so they will see the updated metadata as soon as the repodata sync completes. No cache invalidation is required for internal S3 buckets.
