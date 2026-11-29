// Uma matriz por par de percursos. Inteiros representam o escore em unidades de 1/600.
extern "C" __global__ void terreno(const unsigned char* left, const unsigned char* right, int* result)
{
    const int pair = blockIdx.x;
    const int i = threadIdx.x + 1;
    __shared__ int matrix[97][97];
    __shared__ int peak;
    if (i == 1) {
        peak = 0;
        matrix[0][0] = 0;
    }
    matrix[i][0] = 0;
    matrix[0][i] = 0;
    __syncthreads();

    int best = 0;
    for (int diagonal = 2; diagonal <= 192; ++diagonal) {
        const int j = diagonal - i;
        if (j >= 1 && j <= 96) {
            const int a = (pair * 96 + i - 1) * 4;
            const int b = (pair * 96 + j - 1) * 4;
            int delta = 0;
            for (int band = 0; band < 4; ++band) {
                const int d = (int)left[a+band] - (int)right[b+band];
                delta += d < 0 ? -d : d;
            }
            int value = max(0, matrix[i-1][j-1] + 204 - 25*delta);
            value = max(value, matrix[i-1][j] - 102);
            value = max(value, matrix[i][j-1] - 102);
            matrix[i][j] = value;
            best = max(best, value);
        }
        __syncthreads();
    }
    atomicMax(&peak, best);
    __syncthreads();
    if (i == 1) result[pair] = peak;
}
