%{!?medusa_version: %global medusa_version 0.27.1}
%global debug_package %{nil}
%global __os_install_post %(echo '%{__os_install_post}' | sed -e 's|/usr/lib/rpm/brp-python-bytecompile.*||g')
%global __requires_exclude_from ^/opt/medusa/lib/python3\.12/site-packages/.*$

Name:           cassandra-medusa
Version:        %{medusa_version}
Release:        1%{?dist}
Summary:        Cassandra backup tool with embedded Python 3.12 virtualenv
License:        Apache-2.0

# python312-embedded must be installed on the build machine before rpmbuild runs,
# because the install section invokes /opt/medusa/python312/bin/python3.12 directly.
# The Makefile docker-build target handles this ordering automatically.
Requires:       python312-embedded
Requires:       openssl11-libs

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

# 3. Strip buildroot prefix from all files in bin/ (shebangs, activate scripts, etc).
find %{buildroot}/opt/medusa/bin -maxdepth 1 -type f \
    -exec sed -i "s|%{buildroot}||g" {} \;

# 4. Fix pyvenv.cfg if it contains the buildroot path (it usually doesn't, but be safe).
sed -i "s|%{buildroot}||g" %{buildroot}/opt/medusa/pyvenv.cfg

# 5. Create /usr/bin symlinks.
mkdir -p %{buildroot}/usr/bin
ln -sf /opt/medusa/bin/medusa %{buildroot}/usr/bin/medusa
ln -sf /opt/medusa/bin/medusa-wrapper %{buildroot}/usr/bin/medusa-wrapper

%files
%dir /opt/medusa
/opt/medusa/bin
/opt/medusa/lib
/opt/medusa/lib64
/opt/medusa/include
/opt/medusa/pyvenv.cfg
/usr/bin/medusa
/usr/bin/medusa-wrapper

%changelog
* Sun Apr 19 2026 Build <build@localhost> - %{version}-1
- Initial package
