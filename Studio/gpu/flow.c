#ifdef _WIN32
#include <windows.h>
#else
#include <dlfcn.h>
#include <stdlib.h>
#define HMODULE void*
#define __declspec(x)
#define FreeLibrary dlclose
#define GetProcAddress dlsym
#define LoadLibraryExW(a,b,c) dlopen("libnvidia-opticalflow.so.1",RTLD_NOW|RTLD_LOCAL)
#endif
typedef struct NV_OF_ROI_RECT NV_OF_ROI_RECT;
#include "nvOpticalFlowCuda.h"
typedef struct {
  HMODULE dll;
  NV_OF_CUDA_API_FUNCTION_LIST fn;
  NvOFHandle handle;
  NvOFGPUBufferHandle buf[3];
} Session;
__declspec(dllexport) void finish(Session *s) {
  if (!s)
    return;
  for (int i = 0; i < 3; i++)
    if (s->buf[i])
      s->fn.nvOFDestroyGPUBufferCuda(s->buf[i]);
  if (s->handle)
    s->fn.nvOFDestroy(s->handle);
  if (s->dll)
    FreeLibrary(s->dll);
  free(s);
}
__declspec(dllexport) Session *begin(CUcontext ctx, int w, int h,
                                     CUdeviceptr *ptr, int *stride) {
  Session *s = calloc(1, sizeof(*s));
  if (!s)
    return NULL;
  s->dll = LoadLibraryExW(L"nvofapi64.dll", NULL, LOAD_LIBRARY_SEARCH_SYSTEM32);
  if (!s->dll)
    goto failed;
  typedef NV_OF_STATUS(NVOFAPI * Factory)(uint32_t,
                                          NV_OF_CUDA_API_FUNCTION_LIST *);
  Factory factory =
      (Factory)GetProcAddress(s->dll, "NvOFAPICreateInstanceCuda");
  if (!factory || factory(NV_OF_API_VERSION, &s->fn) ||
      s->fn.nvCreateOpticalFlowCuda(ctx, &s->handle))
    goto failed;
  NV_OF_INIT_PARAMS init = {0};
  init.width = w;
  init.height = h;
  init.outGridSize = NV_OF_OUTPUT_VECTOR_GRID_SIZE_4;
  init.mode = NV_OF_MODE_OPTICALFLOW;
  init.perfLevel = NV_OF_PERF_LEVEL_SLOW;
  if (s->fn.nvOFInit(s->handle, &init))
    goto failed;
  for (int i = 0; i < 3; i++) {
    NV_OF_BUFFER_DESCRIPTOR d = {w, h, NV_OF_BUFFER_USAGE_INPUT,
                                 NV_OF_BUFFER_FORMAT_GRAYSCALE8};
    if (i == 2) {
      d.width = (w + 3) / 4;
      d.height = (h + 3) / 4;
      d.bufferUsage = NV_OF_BUFFER_USAGE_OUTPUT;
      d.bufferFormat = NV_OF_BUFFER_FORMAT_SHORT2;
    }
    NV_OF_CUDA_BUFFER_STRIDE_INFO st = {0};
    if (s->fn.nvOFCreateGPUBufferCuda(
            s->handle, &d, NV_OF_CUDA_BUFFER_TYPE_CUDEVICEPTR, &s->buf[i]) ||
        s->fn.nvOFGPUBufferGetStrideInfo(s->buf[i], &st))
      goto failed;
    ptr[i] = s->fn.nvOFGPUBufferGetCUdeviceptr(s->buf[i]);
    stride[i] = st.strideInfo[0].strideXInBytes;
    if (!ptr[i] || stride[i] < w)
      goto failed;
  }
  return s;
failed:
  finish(s);
  return NULL;
}
__declspec(dllexport) int calculate(Session *s) {
  NV_OF_EXECUTE_INPUT_PARAMS in = {0};
  NV_OF_EXECUTE_OUTPUT_PARAMS out = {0};
  in.inputFrame = s->buf[0];
  in.referenceFrame = s->buf[1];
  in.disableTemporalHints = NV_OF_TRUE;
  out.outputBuffer = s->buf[2];
  return s->fn.nvOFExecute(s->handle, &in, &out);
}
