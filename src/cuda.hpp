#pragma once
#include <cstddef>
namespace nilc {
void dense_cuda(int device, unsigned long long revision, const double *weights,
                const double *offset, const double *output, const double *bias,
                const double *input, double *result, std::size_t count);
}
