FROM ubuntu:24.04 AS source
ARG LLVM_COMMIT=249c0fc18a453e69d8e016e1283377a7c4847074
ARG BUILD_JOBS=2
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    ca-certificates clang cmake git lld ninja-build python3 zlib1g-dev libzstd-dev \
    libxml2-dev libedit-dev liblzma-dev \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /src/llvm-project
RUN git init && git remote add origin https://github.com/llvm/llvm-project.git \
    && git fetch --depth 1 origin "$LLVM_COMMIT" && git checkout --detach FETCH_HEAD \
    && test "$(git rev-parse HEAD)" = "$LLVM_COMMIT"
FROM source AS builder
ARG BUILD_JOBS=3
RUN cmake -G Ninja -S llvm -B /build/llvm \
    -DLLVM_ENABLE_PROJECTS="bolt;lld" -DLLVM_TARGETS_TO_BUILD=X86 \
    -DCMAKE_BUILD_TYPE=Release -DLLVM_ENABLE_ASSERTIONS=ON \
    -DCMAKE_C_FLAGS_RELEASE='-O1 -DNDEBUG' -DCMAKE_CXX_FLAGS_RELEASE='-O1 -DNDEBUG' \
    -DLLVM_USE_LINKER=lld -DLLVM_PARALLEL_LINK_JOBS=1 \
    -DBOLT_CLANG_EXE=/usr/bin/clang -DBOLT_LLD_EXE=/usr/bin/ld.lld \
    && ninja -C /build/llvm -j"$BUILD_JOBS" llvm-bolt merge-fdata \
        llvm-mc llvm-nm llvm-objdump lld FileCheck \
    && mkdir -p /opt/bolt-baseline/bin \
    && cp /build/llvm/bin/llvm-bolt /opt/bolt-baseline/bin/
COPY patches/bolt-optimization.patch /tmp/bolt-optimization.patch
COPY scripts/test-upstream-case.sh /tmp/test-upstream-case.sh
RUN git apply --check /tmp/bolt-optimization.patch \
    && git apply /tmp/bolt-optimization.patch \
    && ninja -C /build/llvm -j"$BUILD_JOBS" llvm-bolt not \
    && bash /tmp/test-upstream-case.sh \
    && mkdir -p /opt/bolt/bin /opt/bolt/lib \
    && cp /build/llvm/bin/llvm-bolt /build/llvm/bin/merge-fdata \
       /build/llvm/bin/llvm-mc /build/llvm/bin/llvm-nm /build/llvm/bin/llvm-objdump \
       /build/llvm/bin/lld /build/llvm/bin/FileCheck /opt/bolt/bin/ \
    && ln -s llvm-bolt /opt/bolt/bin/perf2bolt \
    && ln -s lld /opt/bolt/bin/ld.lld \
    && find /build/llvm/lib -name 'libbolt_rt*.a' -exec cp {} /opt/bolt/lib/ \;

FROM ubuntu:24.04 AS runtime
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    binutils ca-certificates clang lld python3 time libxml2 libedit2 liblzma5 libzstd1 zlib1g \
    && rm -rf /var/lib/apt/lists/*
COPY --from=builder /opt/bolt/ /opt/bolt/
COPY --from=builder /opt/bolt-baseline/ /opt/bolt-baseline/
RUN mkdir -p /opt/bolt-baseline/lib \
    && cp /opt/bolt/lib/libbolt_rt*.a /opt/bolt-baseline/lib/
ENV PATH="/opt/bolt/bin:$PATH"
WORKDIR /project
COPY workloads/ workloads/
COPY scripts/ scripts/
COPY docs/ docs/
COPY patches/ patches/
COPY README.md README.md
COPY --from=builder /src/llvm-project/bolt/test/link_fdata.py third_party/llvm-project/bolt/test/link_fdata.py
RUN python3 scripts/test-alignment.py --tools /opt/bolt/bin \
    --baseline /opt/bolt-baseline/bin/llvm-bolt --output /tmp/build-validation
CMD ["python3", "scripts/test-alignment.py", "--tools", "/opt/bolt/bin", "--baseline", "/opt/bolt-baseline/bin/llvm-bolt", "--output", "/project/results/correctness"]
