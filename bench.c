/* Build with -DGEM5_ROI for gem5 work markers; native build is for checksums. */
#include <errno.h>
#include <inttypes.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#ifdef GEM5_ROI
#include <gem5/m5ops.h>
#define ROI_BEGIN() m5_work_begin(0, 0)
#define ROI_END() m5_work_end(0, 0)
#else
#define ROI_BEGIN() ((void)0)
#define ROI_END() ((void)0)
#endif
static int positive(const char *text, uint64_t *value) {
    char *end;
    if (!text[0] || text[0] == '-') return 0;
    errno = 0;
    *value = strtoull(text, &end, 10);
    return !errno && !*end && *value > 0;
}
int main(int argc, char **argv) {
    const char *mode = argc > 1 ? argv[1] : "seq";
    uint64_t mb = 16, passes = 2;
    if (argc > 4 || (strcmp(mode, "seq") && strcmp(mode, "stride3") &&
        strcmp(mode, "random")) || (argc > 2 && !positive(argv[2], &mb)) ||
        (argc > 3 && !positive(argv[3], &passes)) || mb > SIZE_MAX / 1048576) {
        fprintf(stderr, "Usage: bench [seq|stride3|random] [positive MiB] [positive passes]\n");
        return 2;
    }
    size_t n = (size_t)mb * 1048576 / sizeof(uint64_t);
    uint64_t *a = malloc(n * sizeof(*a));
    if (!a) { perror("malloc"); return 1; }
    for (size_t i = 0; i < n; ++i) a[i] = i;
    uint64_t sum = 0, x = 12345;
    ROI_BEGIN();
    for (uint64_t p = 0; p < passes; ++p) {
        if (!strcmp(mode, "seq")) {
            for (size_t i = 0; i < n; ++i) sum += a[i];
        } else if (!strcmp(mode, "stride3")) {
            for (size_t i = 0; i < n; i += 24) sum += a[i];
        } else {
            for (size_t k = 0; k < n / 8; ++k) {
                x = x * UINT64_C(6364136223846793005) + UINT64_C(1442695040888963407);
                sum += a[(x >> 20) % n];
            }
        }
    }
    ROI_END();
    printf("checksum=%" PRIu64 "\n", sum);
    free(a);
    return 0;
}
