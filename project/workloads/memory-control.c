/* Negative control: dependent memory accesses, deterministic output. */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
  unsigned rounds = argc > 1 ? (unsigned)strtoul(argv[1], NULL, 10) : 4;
  const uint32_t n = 1u << 23;
  uint32_t *next = malloc((size_t)n * sizeof(*next));
  if (!next || !rounds) return 2;
  /* Odd affine multiplier creates a permutation modulo power-of-two. */
  for (uint32_t i = 0; i < n; ++i) next[i] = (i * 1664525u + 1013904223u) & (n - 1);
  uint32_t pos = 0;
  for (uint64_t i = 0; i < (uint64_t)n * rounds; ++i) pos = next[pos];
  printf("memory-checksum=%u\n", pos);
  free(next);
  return 0;
}
