# cassandra-medusa RPM Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Produce two RPMs for Amazon Linux 2 / x86_64 — `python312-embedded` (CPython 3.12 compiled from source into `/opt/medusa/python312/`) and `cassandra-medusa` (a venv at `/opt/medusa/` with `cassandra-medusa[S3]` installed and a `/usr/bin/medusa` symlink).

**Architecture:** Two-spec approach: `python312-embedded` owns the Python interpreter and recompiles only when the Python version changes; `cassandra-medusa` depends on it, runs pip at build time, and handles shebang rewriting so paths are correct on the target machine. Builds run inside an Amazon Linux 2 Docker container via `make docker-build` so the build host does not need to be AL2. The resulting RPMs land in `RPMS/x86_64/` on the host via a bind mount.

**Tech Stack:** `rpmbuild`, CPython 3.12 (compiled from source), `pip`, `python -m venv`, Docker (`amazonlinux:2`)

---

## File Map

| File | Action | Responsibility |
|---|---|---|
| `SPECS/python312-embedded.spec` | Create | Compiles Python 3.12, installs to `/opt/medusa/python312/` |
| `SPECS/cassandra-medusa.spec` | Create | Creates venv, pip-installs medusa, rewrites shebangs, declares symlink |
| `Makefile` | Create | `make docker-build` (build in AL2 container), `make docker-test` (smoke test in AL2 container), `make all` (native AL2 build) |
| `SOURCES/.gitignore` | Create | Ignores `*.tgz` / `*.tar.gz` so tarballs are not committed |
| `.gitignore` | Create | Ignores `BUILD/`, `BUILDROOT/`, `RPMS/`, `SRPMS/` |

---

## Task 1: Repository scaffolding

**Files:**
- Create: `.gitignore`
- Create: `SOURCES/.gitignore`
- Create: `SPECS/`, `SOURCES/`, `BUILD/`, `BUILDROOT/`, `RPMS/`, `SRPMS/` directories

- [ ] **Step 1: Create rpmbuild working directories**

```bash
mkdir -p SPECS SOURCES BUILD BUILDROOT RPMS SRPMS
```

- [ ] **Step 2: Create top-level `.gitignore`**

Create `/.gitignore`:
```
BUILD/
BUILDROOT/
RPMS/
SRPMS/
```

- [ ] **Step 3: Create `SOURCES/.gitignore`**

Create `/SOURCES/.gitignore`:
```
*.tgz
*.tar.gz
*.tar.bz2
*.tar.xz
```

- [ ] **Step 4: Commit**

```bash
git init
git add .gitignore SOURCES/.gitignore SPECS/ SOURCES/
git commit -m "chore: initialize rpmbuild repository structure"
```

---

## Task 2: Makefile

**Files:**
- Create: `Makefile`

The Makefile has three build modes:
- `make docker-build` — builds both RPMs inside an AL2 container (primary workflow for non-AL2 hosts)
- `make docker-test` — installs both RPMs in a fresh AL2 container and runs smoke tests
- `make all` — native AL2 build (for when running directly on AL2, e.g. CI)

- [ ] **Step 1: Create `Makefile`**

Create `/Makefile`:
```makefile
TOPDIR         := $(shell pwd)
PYTHON_VERSION := 3.12.10
MEDUSA_VERSION := 0.28.0
DOCKER_IMAGE   := amazonlinux:2

PYTHON_RPM     := RPMS/x86_64/python312-embedded-$(PYTHON_VERSION)-1.amzn2.x86_64.rpm
MEDUSA_RPM     := RPMS/x86_64/cassandra-medusa-$(MEDUSA_VERSION)-1.amzn2.x86_64.rpm
PYTHON_TARBALL := SOURCES/Python-$(PYTHON_VERSION).tgz

.PHONY: all python medusa docker-build docker-test clean

## Build both RPMs inside an Amazon Linux 2 Docker container.
## RPMs land in RPMS/x86_64/ on the host via bind mount.
docker-build: $(PYTHON_TARBALL)
	docker run --rm \
		-v $(TOPDIR):/build \
		-w /build \
		$(DOCKER_IMAGE) \
		/bin/bash -c " \
			set -e && \
			yum groupinstall -y 'Development Tools' && \
			yum install -y openssl-devel bzip2-devel libffi-devel \
			              zlib-devel xz-devel sqlite-devel rpm-build && \
			make python && \
			rpm -Uvh --force RPMS/x86_64/python312-embedded-$(PYTHON_VERSION)-1.amzn2.x86_64.rpm && \
			make medusa"

## Install both RPMs in a fresh AL2 container and run smoke tests.
docker-test:
	docker run --rm \
		-v $(TOPDIR)/RPMS:/rpms:ro \
		$(DOCKER_IMAGE) \
		/bin/bash -c " \
			set -e && \
			rpm -ivh /rpms/x86_64/python312-embedded-$(PYTHON_VERSION)-1.amzn2.x86_64.rpm \
			         /rpms/x86_64/cassandra-medusa-$(MEDUSA_VERSION)-1.amzn2.x86_64.rpm && \
			echo '--- medusa version ---' && \
			medusa --version && \
			echo '--- symlink check ---' && \
			ls -la /usr/bin/medusa && \
			echo '--- shebang check ---' && \
			head -1 /opt/medusa/bin/medusa && \
			echo '--- python version ---' && \
			/opt/medusa/bin/python --version"

## Build both RPMs natively. Requires running on Amazon Linux 2.
all: python
	rpm -Uvh --force $(PYTHON_RPM)
	$(MAKE) medusa

## Build only the python312-embedded RPM (downloads tarball if missing).
python: $(PYTHON_TARBALL)
	rpmbuild -ba SPECS/python312-embedded.spec \
		--define "_topdir $(TOPDIR)" \
		--define "python_version $(PYTHON_VERSION)"

## Build only the cassandra-medusa RPM. Requires python312-embedded to be installed.
medusa:
	rpmbuild -ba SPECS/cassandra-medusa.spec \
		--define "_topdir $(TOPDIR)" \
		--define "medusa_version $(MEDUSA_VERSION)"

$(PYTHON_TARBALL):
	curl -L -o $@ https://www.python.org/ftp/python/$(PYTHON_VERSION)/Python-$(PYTHON_VERSION).tgz

clean:
	rm -rf BUILD BUILDROOT RPMS SRPMS
```

- [ ] **Step 2: Verify Makefile parses**

```bash
make --dry-run docker-build
```

Expected: prints the docker run command without executing it. No parse errors.

- [ ] **Step 3: Commit**

```bash
git add Makefile
git commit -m "chore: add Makefile with docker-build and docker-test targets"
```

---

## Task 3: python312-embedded.spec

**Files:**
- Create: `SPECS/python312-embedded.spec`

- [ ] **Step 1: Create `SPECS/python312-embedded.spec`**

Create `/SPECS/python312-embedded.spec`:
```spec
%{!?python_version: %global python_version 3.12.10}

Name:           python312-embedded
Version:        %{python_version}
Release:        1%{?dist}
Summary:        Embedded CPython 3.12 for cassandra-medusa
License:        PSF-2.0
Source0:        Python-%{version}.tgz

BuildRequires:  gcc make
BuildRequires:  openssl-devel bzip2-devel libffi-devel
BuildRequires:  zlib-devel xz-devel sqlite-devel

%description
CPython 3.12 compiled from source and installed to /opt/medusa/python312/.
Intended solely for use by the cassandra-medusa package.

%prep
%setup -q -n Python-%{version}

%build
./configure \
    --prefix=/opt/medusa/python312 \
    --enable-optimizations \
    --with-ensurepip=install
make -j$(nproc)

%install
make install DESTDIR=%{buildroot}

%files
%dir /opt/medusa
%dir /opt/medusa/python312
/opt/medusa/python312/*

%changelog
* Sat Apr 19 2026 Build <build@localhost> - %{version}-1
- Initial package
```

Note: `--enable-optimizations` enables PGO and adds significant build time (10–20 min inside Docker). Remove it if you need faster iteration.

- [ ] **Step 2: Commit**

```bash
git add SPECS/python312-embedded.spec
git commit -m "feat: add python312-embedded RPM spec"
```

---

## Task 4: cassandra-medusa.spec

**Files:**
- Create: `SPECS/cassandra-medusa.spec`

- [ ] **Step 1: Create `SPECS/cassandra-medusa.spec`**

Create `/SPECS/cassandra-medusa.spec`:
```spec
%{!?medusa_version: %global medusa_version 0.28.0}

Name:           cassandra-medusa
Version:        %{medusa_version}
Release:        1%{?dist}
Summary:        Cassandra backup tool with embedded Python 3.12 virtualenv
License:        Apache-2.0

# python312-embedded must be installed on the build machine before rpmbuild runs,
# because %install invokes /opt/medusa/python312/bin/python3.12 directly.
# The Makefile docker-build target handles this ordering automatically.
Requires:       python312-embedded

%description
cassandra-medusa[S3] installed in a Python 3.12 virtualenv at /opt/medusa/.
Provides /usr/bin/medusa as a symlink into the virtualenv.

%prep
# No sources — pip fetches cassandra-medusa from PyPI at build time.

%build
# No compilation — pip handles everything in %%install.

%install
# 1. Create virtualenv using the embedded Python.
/opt/medusa/python312/bin/python3.12 -m venv %{buildroot}/opt/medusa

# 2. Upgrade pip, then install cassandra-medusa[S3].
%{buildroot}/opt/medusa/bin/pip install --upgrade pip
%{buildroot}/opt/medusa/bin/pip install 'cassandra-medusa[S3]==%{version}'

# 3. Rewrite shebangs: strip the buildroot prefix so scripts work at /opt/medusa/bin/.
#    venv writes shebangs as #!/<buildroot>/opt/medusa/bin/python — remove the buildroot prefix.
find %{buildroot}/opt/medusa/bin -maxdepth 1 -type f \
    -exec sed -i "s|^#!%{buildroot}||" {} \;

# 4. Fix pyvenv.cfg if it contains the buildroot path (it usually doesn't, but be safe).
sed -i "s|%{buildroot}||g" %{buildroot}/opt/medusa/pyvenv.cfg

# 5. Create /usr/bin/medusa symlink.
mkdir -p %{buildroot}/usr/bin
ln -sf /opt/medusa/bin/medusa %{buildroot}/usr/bin/medusa

%files
%dir /opt/medusa
/opt/medusa/bin
/opt/medusa/lib
/opt/medusa/include
/opt/medusa/pyvenv.cfg
/usr/bin/medusa

%changelog
* Sat Apr 19 2026 Build <build@localhost> - %{version}-1
- Initial package
```

- [ ] **Step 2: Commit**

```bash
git add SPECS/cassandra-medusa.spec
git commit -m "feat: add cassandra-medusa RPM spec"
```

---

## Task 5: End-to-end build and smoke test

This task runs the full Docker-based build and verifies the resulting RPMs work correctly,
all without needing AL2 installed on the host.

- [ ] **Step 1: Download the Python tarball**

```bash
make SOURCES/Python-3.12.10.tgz
```

Expected: `SOURCES/Python-3.12.10.tgz` appears (≈25 MB).

- [ ] **Step 2: Run the Docker build**

```bash
make docker-build
```

Expected: Docker pulls `amazonlinux:2` (first run), installs build deps, compiles Python 3.12 (15–30 min with `--enable-optimizations`), then pip-installs medusa. When done:

```bash
ls -lh RPMS/x86_64/
```

Expected output (both files present):
```
python312-embedded-3.12.10-1.amzn2.x86_64.rpm
cassandra-medusa-0.28.0-1.amzn2.x86_64.rpm
```

- [ ] **Step 3: Inspect RPM contents**

```bash
docker run --rm -v $(pwd)/RPMS:/rpms:ro amazonlinux:2 \
    rpm -qlp /rpms/x86_64/cassandra-medusa-0.28.0-1.amzn2.x86_64.rpm \
    | grep -E '^/usr/bin|^/opt/medusa/bin'
```

Expected output includes:
```
/opt/medusa/bin/medusa
/opt/medusa/bin/python
/opt/medusa/bin/pip
/usr/bin/medusa
```

- [ ] **Step 4: Run smoke tests**

```bash
make docker-test
```

Expected output (no errors, all checks pass):
```
--- medusa version ---
medusa, version 0.28.0
--- symlink check ---
lrwxrwxrwx 1 root root ... /usr/bin/medusa -> /opt/medusa/bin/medusa
--- shebang check ---
#!/opt/medusa/bin/python
--- python version ---
Python 3.12.10
```

- [ ] **Step 5: Commit**

```bash
git add .
git commit -m "chore: verified end-to-end docker build and smoke tests pass"
```
