# cassandra-medusa RPM Design

## Overview

Two RPM packages for Amazon Linux 2 (x86_64) that together deliver a fully self-contained
`cassandra-medusa[S3]` installation with an embedded Python 3.12. The split lets medusa
version bumps rebuild in minutes without recompiling Python.

## Packages

### `python312-embedded`

Compiles CPython 3.12 from source and installs it to `/opt/medusa/python312/`. This RPM
changes only when the Python version changes.

- **Version**: tracks CPython (e.g., `3.12.10`)
- **Source**: `Python-3.12.10.tgz` placed in `SOURCES/` (not committed to git)
- **Configure flags**: `--prefix=/opt/medusa/python312 --enable-optimizations --with-ensurepip=install`
- **Build deps**: `gcc`, `make`, `openssl-devel`, `bzip2-devel`, `libffi-devel`, `zlib-devel`, `xz-devel`, `sqlite-devel`
- **Owns**: all of `/opt/medusa/python312/`

### `cassandra-medusa`

Creates a venv at `/opt/medusa/` using the embedded Python, pip-installs
`cassandra-medusa[S3]`, rewrites shebangs, and declares the `/usr/bin/medusa` symlink.

- **Version**: tracks upstream cassandra-medusa (e.g., `0.28.0`)
- **Requires**: `python312-embedded`
- **Storage backend**: S3 only (`cassandra-medusa[S3]`)
- **Owns**: `/opt/medusa/` (excluding `python312/`) and `/usr/bin/medusa`

## Directory Layout

```
/opt/medusa/
├── python312/          ← python312-embedded RPM
│   ├── bin/python3.12
│   ├── lib/python3.12/
│   └── ...
├── bin/                ← cassandra-medusa RPM (venv)
│   ├── medusa
│   ├── python
│   └── pip
├── lib/                ← venv site-packages
└── include/

/usr/bin/medusa         ← symlink → /opt/medusa/bin/medusa
```

## Shebang Rewriting

When `python -m venv` runs inside `%{buildroot}`, all generated scripts receive shebangs
pointing to the buildroot path, which does not exist on target machines. The `%install`
section runs:

```bash
find %{buildroot}/opt/medusa/bin -type f | xargs grep -lI '^#!' | \
    xargs sed -i 's|^#!.*python.*|#!/opt/medusa/bin/python|'
```

This is the standard approach for bundled virtualenv RPMs.

## Repository Layout

```
cassandra-medusa-rpm/
├── SPECS/
│   ├── python312-embedded.spec
│   └── cassandra-medusa.spec
├── SOURCES/            ← .gitignored; Python-3.12.x.tgz dropped here manually
├── docs/
│   └── superpowers/specs/
│       └── 2026-04-19-cassandra-medusa-rpm-design.md
└── Makefile
```

## Directory Ownership

`/opt/medusa/` itself is declared as a shared `%dir` in both specs — RPM permits multiple
packages to own the same directory. `python312-embedded` exclusively owns `/opt/medusa/python312/`;
`cassandra-medusa` exclusively owns `/opt/medusa/bin/`, `/opt/medusa/lib/`, and
`/opt/medusa/include/`.

## Makefile Targets

| Target        | Action                                                                 |
|---------------|------------------------------------------------------------------------|
| `make python` | `rpmbuild -ba SPECS/python312-embedded.spec`                           |
| `make medusa` | `rpmbuild -ba SPECS/cassandra-medusa.spec`                             |
| `make all`    | Builds python RPM, installs it locally (sudo rpm -U), then builds medusa |

All targets pass `--define "_topdir $(PWD)"` so `~/rpmbuild` is never used.

`make all` must install the python312-embedded RPM on the build machine before building
cassandra-medusa, because `%install` in the medusa spec invokes
`/opt/medusa/python312/bin/python3.12` directly.

## Build Machine Prerequisites

```bash
sudo yum groupinstall "Development Tools"
sudo yum install openssl-devel bzip2-devel libffi-devel zlib-devel xz-devel sqlite-devel rpm-build
```

## Smoke Test

```bash
sudo rpm -i python312-embedded-*.rpm cassandra-medusa-*.rpm
medusa --version
/opt/medusa/bin/python --version
```

## Out of Scope (deferred)

- RPM hosting / yum repo setup
- CI/CD pipeline for automated builds
- GCS or Azure storage backends
