/* Deterministic round-trip workload using upstream libzstd, not a reimplementation. */
#include "zstd.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char **argv) {
  int rounds = argc > 1 ? atoi(argv[1]) : 50;
  uint32_t seed = argc > 2 ? (uint32_t)strtoul(argv[2], NULL, 10) : 17;
  const size_t size = 8u * 1024u * 1024u;
  unsigned char *input = malloc(size), *decoded = malloc(size);
  void *compressed = malloc(ZSTD_compressBound(size));
  if (!input || !decoded || !compressed || rounds < 1)
    return 2;
  for (size_t i = 0; i < size; ++i) {
    seed ^= seed << 13; seed ^= seed >> 17; seed ^= seed << 5;
    input[i] = (i % 1024 < 800) ? (unsigned char)('a' + i % 26) : (unsigned char)seed;
  }
  uint64_t checksum = 0;
  for (int i = 0; i < rounds; ++i) {
    size_t n = ZSTD_compress(compressed, ZSTD_compressBound(size), input, size, 3);
    if (ZSTD_isError(n)) return 3;
    size_t d = ZSTD_decompress(decoded, size, compressed, n);
    if (ZSTD_isError(d) || d != size || memcmp(input, decoded, size)) return 4;
    checksum += n;
  }
  printf("zstd-bytes=%llu\n", (unsigned long long)checksum);
  free(input); free(decoded); free(compressed);
  return 0;
}
