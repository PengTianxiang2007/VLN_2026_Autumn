#include "ggml.h"
#include <cuda_runtime_api.h>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>
#include <cstdlib>
void get_rows_cuda(const void *, ggml_type, const int32_t *, void *, ggml_type,
                   int64_t, size_t, size_t, size_t, int64_t, int64_t, int64_t,
                   size_t, size_t, size_t, size_t, size_t, size_t, cudaStream_t);
#define OK(x) do { auto rc=(x); if(rc!=cudaSuccess){fprintf(stderr,"%s\n",cudaGetErrorString(rc));return 1;} } while(0)
int main(){
  const int w=128, nr=257, nidx=97;
  int count=0;
  OK(cudaGetDeviceCount(&count));
  if(count!=1)return 3;
  size_t stride=ggml_row_size(GGML_TYPE_IQ4_NL,w);
  if(stride!=72)return 4;
  std::vector<uint8_t> weights(stride*nr);
  for(int i=0;i<nr*w/32;i++){
     ggml_fp16_t d=ggml_fp32_to_fp16(float(i%29-14)*.00071f);
     std::memcpy(weights.data()+18*i,&d,2);
     for(int j=0;j<16;j++)weights[18*i+j+2]=(91*i+7*j+3)%256;
  }
  std::vector<int32_t> idx(nidx);
  std::vector<float> gold(nidx*w),actual(nidx*w);
  auto trait=ggml_get_type_traits(GGML_TYPE_IQ4_NL);
  for(int j=0;j<nidx;j++){
     idx[j]=j==0?nr-1:(47*j)%nr;
     trait->to_float(weights.data()+idx[j]*stride,gold.data()+w*j,w);
  }
  void *x,*ids,*dst;
  OK(cudaMalloc(&x,weights.size())); OK(cudaMalloc(&ids,nidx*4)); OK(cudaMalloc(&dst,nidx*w*4));
  OK(cudaMemcpy(x,weights.data(),weights.size(),cudaMemcpyHostToDevice));
  OK(cudaMemcpy(ids,idx.data(),nidx*4,cudaMemcpyHostToDevice));
  get_rows_cuda(x,GGML_TYPE_IQ4_NL,(int32_t*)ids,dst,GGML_TYPE_F32,w,stride,stride*nr,stride*nr,
                nidx,1,1,4,nidx*4,nidx*4,w*4,w*4*nidx,w*4*nidx,nullptr);
  OK(cudaGetLastError());
  OK(cudaMemcpy(actual.data(),dst,nidx*w*4,cudaMemcpyDeviceToHost));
  for(size_t i=0;i<actual.size();i++){
    if(actual[i]!=gold[i]){fprintf(stderr,"mismatch %zu %g %g\n",i,actual[i],gold[i]);return 5;}
  }
  printf("PASS IQ4_NL 128-wide GET_ROWS %zu values match ggml reference\n",actual.size());
  cudaFree(x);cudaFree(ids);cudaFree(dst);
}
