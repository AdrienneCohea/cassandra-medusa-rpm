TOPDIR         := $(shell pwd)
PYTHON_VERSION := 3.12.10
MEDUSA_VERSION := 0.27.1
DOCKER_IMAGE   := amazonlinux:2

PYTHON_RPM     := RPMS/x86_64/python312-embedded-$(PYTHON_VERSION)-1.amzn2.x86_64.rpm
MEDUSA_RPM     := RPMS/x86_64/cassandra-medusa-$(MEDUSA_VERSION)-1.amzn2.x86_64.rpm
PYTHON_TARBALL := SOURCES/Python-$(PYTHON_VERSION).tgz
S3_BUCKET      := s3://my-company-rpms/amzn2/x86_64

.PHONY: all python medusa docker-build docker-test upload clean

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
			yum install -y openssl11-devel bzip2-devel libffi-devel \
			              zlib-devel xz-devel sqlite-devel rpm-build && \
			[ -f RPMS/x86_64/python312-embedded-$(PYTHON_VERSION)-1.amzn2.x86_64.rpm ] || make python && \
			rpm -Uvh --force RPMS/x86_64/python312-embedded-$(PYTHON_VERSION)-1.amzn2.x86_64.rpm && \
			make medusa"

## Install both RPMs in a fresh AL2 container and run smoke tests.
docker-test:
	docker run --rm \
		-v $(TOPDIR)/RPMS:/rpms:ro \
		$(DOCKER_IMAGE) \
		/bin/bash -c " \
			set -e && \
			yum install -y openssl11-libs && \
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

## Upload both RPMs to S3. EC2 instance roles provide auth — no credentials needed.
## Override bucket with: make upload S3_BUCKET=s3://your-bucket/path
upload:
	aws s3 cp $(PYTHON_RPM) $(S3_BUCKET)/
	aws s3 cp $(MEDUSA_RPM) $(S3_BUCKET)/

clean:
	docker run --rm \
		-v $(TOPDIR):/build \
		-w /build \
		$(DOCKER_IMAGE) \
		rm -rf BUILD BUILDROOT RPMS SRPMS
