/* Controlled instruction-footprint experiment, not a production application. */
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <utility>

template <unsigned N>
__attribute__((always_inline)) inline std::uint64_t
step(std::uint64_t x, unsigned iterations) noexcept {
  x ^= N * 7919u + 7u;
  for (unsigned i = 0; i < iterations; ++i)
    x = (x ^ (x >> 7)) * UINT64_C(0x9e3779b185ebca87) + N * 17u + 1u;
  return x;
}

template <std::size_t... Indices>
__attribute__((always_inline)) inline std::uint64_t
work_impl(std::uint64_t x, unsigned rounds, unsigned iterations,
     std::index_sequence<Indices...>) noexcept {
  for (unsigned r = 0; r < rounds; ++r) {
    int sequence[] = {(x = step<Indices>(x, iterations), 0)...};
    (void)sequence;
  }
  return x;
}

extern "C" __attribute__((noinline)) std::uint64_t
work_small(std::uint64_t x, unsigned rounds, unsigned iterations) noexcept {
  return work_impl(x, rounds, iterations, std::make_index_sequence<128>{});
}

extern "C" __attribute__((noinline)) std::uint64_t
work_large(std::uint64_t x, unsigned rounds, unsigned iterations) noexcept {
  return work_impl(x, rounds, iterations, std::make_index_sequence<768>{});
}

int main(int argc, char **argv) {
  unsigned rounds = argc > 1 ? (unsigned)std::strtoul(argv[1], nullptr, 10) : 100;
  unsigned iterations = argc > 2 ? (unsigned)std::strtoul(argv[2], nullptr, 10) : 24;
  char mode = argc > 3 ? argv[3][0] : 'b';
  std::uint64_t x = argc > 4 ? std::strtoull(argv[4], nullptr, 10) : 17;
  if (!rounds || !iterations || (mode != 's' && mode != 'l' && mode != 'b'))
    return 2;
  if (mode == 's' || mode == 'b')
    x = work_small(x, rounds, iterations);
  if (mode == 'l' || mode == 'b')
    x = work_large(x, rounds, iterations);
  std::printf("frontend-checksum=%llu\n", (unsigned long long)x);
  return 0;
}
