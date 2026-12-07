/* Skewed frontend-pressure experiment for budgeted basic-block alignment.
 *
 * Why this workload exists:
 *   frontend-pressure.cpp gives every inlined step block roughly the same
 *   execution count, so "taken entries per padding byte" has little signal.
 *   Here a deterministic xorshift stream sends ~90% of dispatches to one pair
 *   of large hot functions, ~7% to two mid-size functions and ~3% to a cold
 *   path.  Indirect calls add BTB pressure.  The hot routines together exceed
 *   a 32 KiB L1 instruction cache, so alignment choices can plausibly matter.
 *
 * This is a controlled microbenchmark, not a production application.
 */
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <utility>

namespace {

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
work_impl(std::uint64_t x, unsigned iterations,
          std::index_sequence<Indices...>) noexcept {
  int sequence[] = {(x = step<Indices>(x, iterations), 0)...};
  (void)sequence;
  return x;
}

#define DEFINE_PATH(NAME, WIDTH, SALT)                                        \
  extern "C" __attribute__((noinline)) std::uint64_t NAME(                    \
      std::uint64_t x, unsigned iterations) noexcept {                        \
    return work_impl(x ^ (SALT), iterations, std::make_index_sequence<WIDTH>{}); \
  }

// Two ~15 KiB hot routines, two mid-size routines, one small cold routine.
DEFINE_PATH(skewed_hot_a, 768, UINT64_C(0x9e3779b185ebca80))
DEFINE_PATH(skewed_hot_b, 768, UINT64_C(0x9e3779b185ebca81))
DEFINE_PATH(skewed_mid_a, 256, UINT64_C(0x9e3779b185ebca82))
DEFINE_PATH(skewed_mid_b, 128, UINT64_C(0x9e3779b185ebca83))
DEFINE_PATH(skewed_cold, 64, UINT64_C(0x9e3779b185ebca84))

#undef DEFINE_PATH

using Path = std::uint64_t (*)(std::uint64_t, unsigned) noexcept;

const Path IndirectTable[5] = {skewed_hot_a, skewed_hot_b, skewed_mid_a,
                               skewed_mid_b, skewed_cold};

inline std::uint64_t next_random(std::uint64_t &State) noexcept {
  State ^= State << 13;
  State ^= State >> 7;
  State ^= State << 17;
  return State;
}

inline std::uint64_t dispatch_switch(std::uint64_t X, unsigned Bucket,
                                     unsigned Iterations) noexcept {
  // GNU case ranges keep the hot/mid/cold distribution explicit.
  switch (Bucket) {
  case 0 ... 89:
    return (Bucket & 1) ? skewed_hot_a(X, Iterations)
                        : skewed_hot_b(X, Iterations);
  case 90 ... 96:
    return (Bucket & 1) ? skewed_mid_a(X, Iterations)
                        : skewed_mid_b(X, Iterations);
  default:
    return skewed_cold(X, Iterations);
  }
}

inline unsigned indirect_index(unsigned Bucket) noexcept {
  if (Bucket < 90)
    return Bucket & 1;
  if (Bucket < 97)
    return 2 + (Bucket & 1);
  return 4;
}

} // namespace

int main(int argc, char **argv) {
  unsigned Rounds = argc > 1 ? (unsigned)std::strtoul(argv[1], nullptr, 10) : 600;
  unsigned Iterations = argc > 2 ? (unsigned)std::strtoul(argv[2], nullptr, 10) : 8;
  char Mode = argc > 3 ? argv[3][0] : 'b';
  std::uint64_t State = argc > 4 ? std::strtoull(argv[4], nullptr, 10) : 17;
  if (!Rounds || !Iterations || (Mode != 's' && Mode != 'i' && Mode != 'b'))
    return 2;

  std::uint64_t X = State ^ UINT64_C(0x2545f4914f6cdd1d);
  for (unsigned R = 0; R < Rounds; ++R) {
    unsigned Bucket = (unsigned)(next_random(State) % 100);
    if (Mode == 's' || Mode == 'b')
      X = dispatch_switch(X, Bucket, Iterations);
    if (Mode == 'i' || Mode == 'b')
      X = IndirectTable[indirect_index(Bucket)](X, Iterations);
  }
  std::printf("skewed-checksum=%llu\n", (unsigned long long)X);
  return 0;
}
