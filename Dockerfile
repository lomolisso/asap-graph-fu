# Environment of asap-graph-fu: JAX, GraMi, LLVM/MLIR + Allo, XLS and xlscc (the patched submodules in third_party/).
#   git submodule update --init && docker build -t asap-graph-fu .
# The build takes about 75 minutes (LLVM and the Bazel build of xlscc).

FROM ubuntu:24.04 AS base
ENV DEBIAN_FRONTEND=noninteractive \
    VIRTUAL_ENV=/opt/venv \
    PATH=/opt/venv/bin:/opt/xls/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    LLVM_BUILD_DIR=/opt/llvm-project/build \
    GRAMI_CP=/opt/grami \
    XLSCC_INCLUDE_DIRS=/opt/xls/include,/opt/xls/include/xls/contrib/xlscc/synth_only \
    XLSCC_DEFINES=__SYNTHESIS__,__xlscc__,__AC_OVERRIDE_OVF_UPDATE_BODY=,__AC_OVERRIDE_OVF_UPDATE2_BODY=
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl patch python3.12 python3.12-venv openjdk-17-jdk-headless \
 && rm -rf /var/lib/apt/lists/*

# GraMi (directed graphs), patched, compiled to /opt/grami.
FROM base AS grami
COPY third_party/grami /src
COPY patches/grami /patches
RUN cd /src && for p in /patches/*.patch; do patch -p1 < "$p" || exit 1; done \
 && javac -nowarn -encoding ISO-8859-1 -d /opt/grami $(find GRAMI_DIRECTED_SUBGRAPHS/src -name '*.java')

# LLVM/MLIR at the commit Allo pins (cmake flags from Allo's setup docs), then Allo and JAX in one Python environment.
FROM base AS allo
RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential cmake ninja-build git python3.12-dev \
 && curl -fsSL https://github.com/astral-sh/uv/releases/download/0.13.6/uv-x86_64-unknown-linux-gnu.tar.gz \
    | tar -xz -C /usr/local/bin --strip-components=1 uv-x86_64-unknown-linux-gnu/uv
# Resolve PyPI as of one date, so a rebuild picks the same versions.
ENV UV_EXCLUDE_NEWER=2026-10-30T00:00:00Z
RUN uv venv --python /usr/bin/python3.12 /opt/venv \
 && uv pip install setuptools wheel "nanobind>=2.9,<3.0" PyYAML typing_extensions numpy==2.5.4 ml_dtypes
RUN git init -q /opt/llvm-project && cd /opt/llvm-project \
 && git fetch -q --depth 1 https://github.com/llvm/llvm-project.git 6b09f739c4d085dc39eb9ff220c786bc3aa8c7fb \
 && git checkout -q FETCH_HEAD
RUN cmake -G Ninja -S /opt/llvm-project/llvm -B /opt/llvm-project/build \
      -DLLVM_ENABLE_PROJECTS="clang;mlir;openmp" -DLLVM_BUILD_EXAMPLES=ON \
      -DLLVM_TARGETS_TO_BUILD="host" -DCMAKE_BUILD_TYPE=Release \
      -DLLVM_ENABLE_ASSERTIONS=ON -DLLVM_INSTALL_UTILS=ON \
      -DMLIR_ENABLE_BINDINGS_PYTHON=ON -DPython3_EXECUTABLE=/opt/venv/bin/python \
      -DLLVM_PARALLEL_LINK_JOBS=2 \
 && ninja -C /opt/llvm-project/build -j16
COPY third_party/allo /opt/allo
COPY patches/allo /patches
RUN cd /opt/allo && for p in /patches/*.patch; do patch -p1 < "$p" || exit 1; done \
 && NUM_THREADS=16 uv pip install --no-build-isolation -e . jax==0.12.0 jaxlib==0.12.0 numpy==2.5.4 networkx \
 && find mlir/build \( -name '*.o' -o -name '*.a' \) -delete
# The final image has no LLVM tree: replace Allo's links into it by the files, and keep LLVM's shared libraries.
RUN find /opt/allo -type l -lname '/opt/llvm-project/*' \
      -exec sh -c 'for l; do t="$(readlink "$l")"; rm "$l"; cp -r "$t" "$l"; done' _ {} + \
 && mkdir -p /opt/llvm-lib && cp -a /opt/llvm-project/build/lib/*.so* /opt/llvm-lib/

# XLS: opt_main and codegen_main from the release, xlscc (patched) built with Bazel at the same commit, and the
# headers xlscc needs (its synth_only tree and the ac_types release that XLS pins). Ubuntu 22.04 is XLS's build platform.
FROM ubuntu:22.04 AS xls
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl git python3 python3-dev python-is-python3 \
      libtinfo6 build-essential libxml2-dev liblapack-dev libblas-dev gfortran zip unzip default-jdk \
 && curl -fsSLo /usr/local/bin/bazel https://github.com/bazelbuild/bazelisk/releases/download/v1.30.0/bazelisk-linux-amd64 \
 && chmod +x /usr/local/bin/bazel && useradd -m xls
# Bazel's hermetic Python refuses to run as root.
COPY --chown=xls third_party/xls /home/xls/xls
COPY patches/xls /patches
USER xls
WORKDIR /home/xls/xls
RUN for p in /patches/*.patch; do patch -p1 < "$p" || exit 1; done \
 && bazel --host_jvm_args=-Xmx4g build -c opt --jobs=16 //xls/contrib/xlscc:xlscc \
 && mkdir -p /home/xls/out/bin /home/xls/out/include/xls/contrib/xlscc /home/xls/out/include/ac_datatypes \
 && cp -L bazel-bin/xls/contrib/xlscc/xlscc /home/xls/out/bin/ \
 && cp -rL xls/contrib/xlscc/synth_only /home/xls/out/include/xls/contrib/xlscc/
ARG XLS=xls-v0.0.0-10898-g8ddae8bf4-linux-x64
RUN cd /home/xls/out \
 && curl -fsSLo /tmp/xls.tgz https://github.com/google/xls/releases/download/v0.0.0-10898-g8ddae8bf4/$XLS.tar.gz \
 && echo "055b82894f747e5eca2bb3ba210be8f4d4827b57dadb2861935bd4ae809e4ca3  /tmp/xls.tgz" | sha256sum -c - \
 && tar -xzf /tmp/xls.tgz -C bin --strip-components=1 $XLS/opt_main $XLS/codegen_main \
 && curl -fsSL https://github.com/hlslibs/ac_types/archive/refs/tags/4.8.0.tar.gz \
    | tar -xz -C include/ac_datatypes --strip-components=1 ac_types-4.8.0/include

FROM base
COPY --from=grami /opt/grami /opt/grami
COPY --from=allo /opt/venv /opt/venv
COPY --from=allo /opt/allo /opt/allo
COPY --from=allo /opt/llvm-lib /opt/llvm-project/build/lib
COPY --from=xls /home/xls/out /opt/xls
# Fail the build if a tool is missing (the test file comes from patches/allo and runs xlscc, opt_main, codegen_main).
RUN python -c "import jax, networkx, allo" && java -version && test -f $GRAMI_CP/Dijkstra/main.class \
 && cd /tmp && python3 -m pytest -q -p no:cacheprovider /opt/allo/tests/test_xls_extensions.py
WORKDIR /work
