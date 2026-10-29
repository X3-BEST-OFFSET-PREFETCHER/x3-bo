// bench.c: touches a big array with a chosen access pattern
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>

int main(int argc, char **argv) {
    const char *mode = argc > 1 ? argv[1] : "seq";   // seq | stride3 | random
    size_t mb        = argc > 2 ? strtoul(argv[2], NULL, 10) : 16;
    int passes       = argc > 3 ? atoi(argv[3]) : 2;
    size_t n = mb * 1024 * 1024 / sizeof(uint64_t);  // number of 8-byte words
    uint64_t *a = malloc(n * sizeof(uint64_t));
    if (!a) return 1;
    for (size_t i = 0; i < n; i++) a[i] = i;          // initialise, sequential
    uint64_t sum = 0, x = 12345;
    for (int p = 0; p < passes; p++) {
        if (strcmp(mode, "seq") == 0) {
            for (size_t i = 0; i < n; i++) sum += a[i];            // every word, line after line
        } else if (strcmp(mode, "stride3") == 0) {
            for (size_t i = 0; i < n; i += 24) sum += a[i];        // 24 words = 192 bytes = every 3rd line
        } else {
            for (size_t k = 0; k < n / 8; k++) {                   // random words
                x = x * 6364136223846793005ULL + 1442695040888963407ULL;
                sum += a[(x >> 20) % n];
            }
        }
    }
    printf("%lu\n", (unsigned long)sum);                          // keeps the compiler from deleting the loops
    return 0;
}
