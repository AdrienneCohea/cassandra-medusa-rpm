%{!?python_version: %global python_version 3.12.10}
%global debug_package %{nil}
%global __os_install_post %(echo '%{__os_install_post}' | sed -e 's|/usr/lib/rpm/brp-python-bytecompile.*||g')
%global __requires_exclude ^/usr/local/bin/python$

Name:           python312-embedded
Version:        %{python_version}
Release:        1%{?dist}
Summary:        Embedded CPython 3.12 for cassandra-medusa
License:        PSF-2.0
Source0:        Python-%{version}.tgz

BuildRequires:  gcc make
BuildRequires:  openssl11-devel bzip2-devel libffi-devel
BuildRequires:  zlib-devel xz-devel sqlite-devel

%description
CPython 3.12 compiled from source and installed to /opt/medusa/python312/.
Intended solely for use by the cassandra-medusa package.

%prep
%setup -q -n Python-%{version}

%build
CFLAGS="-I/usr/include/openssl11" \
LDFLAGS="-L/usr/lib64/openssl11 -Wl,-rpath,/usr/lib64/openssl11" \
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
* Sun Apr 19 2026 Build <build@localhost> - %{version}-1
- Initial package
