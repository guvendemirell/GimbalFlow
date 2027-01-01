// CUDA C++ kernels. One sample or output pixel per thread.
#ifdef REFERENCE
#include <cmath>
#define KERNEL extern "C"
#define DEV inline
#define INDEX 0
#define LOOP(n) for (int id=0;id<n;id++)
#else
#define KERNEL extern "C" __global__
#define DEV __device__ __forceinline__
#define LOOP(n) int id=blockIdx.x*blockDim.x+threadIdx.x; if(id>=n)return;
#endif
DEV float halfround(float v,int enabled){
#ifndef REFERENCE
 if(enabled){unsigned short h;asm("cvt.rn.f16.f32 %0,%1;":"=h"(h):"f"(v));asm("cvt.f32.f16 %0,%1;":"=f"(v):"h"(h));}
#endif
 return v;
}
KERNEL void infer(const float *x,const float *model,float *out,int n,int fp16){
 LOOP(n){
 float hidden[48],s=model[2832];
 for(int j=0;j<48;++j){
 float a=model[2760+j];
 for(int i=0;i<33;i++)a+=x[id*33+i]*model[48*i+j];
 hidden[j]=halfround(tanhf(a),fp16);
 }
 for(int j=0;j<24;++j){
 float b=model[2808+j];
 for(int i=0;i<48;++i)b+=hidden[i]*model[1584+24*i+j];
 s+=halfround(tanhf(b),fp16)*model[2736+j];}
 out[id]=s;
 }}
DEV float cubic(float t){
 t=fabsf(t);return t<1.f?(1.25f*t-2.25f)*t*t+1.f:((-.75f*t+3.75f)*t-6.f)*t+3.f;
}
DEV int bound(int i,int n){return i<0?0:(i>=n?n-1:i);}
KERNEL void remap(const unsigned char *src,unsigned char *dst,const float *p,int w,int h,int side){
 LOOP(w*h){
 int u=id%w,v=id/w;
 float x=u-.5f*(w-1),y=v-.5f*(h-1);
 float t=14.f*(side?u:v)/(side?w-1:h-1);
 int b=bound((int)t,14);
 float row=p[4+b]+(t-b)*(p[5+b]-p[4+b]);
 float ax=x*p[0]+y*p[1]+p[2]-(side?0.f:row);
 float ay=y*p[0]-x*p[1]+p[3]-(side?row:0.f);
 int ix=(int)floorf(ax),iy=(int)floorf(ay);
 float r=0,g=0,bl=0;
 for(int j=-1;j<=2;j++)for(int i=-1;i<=2;i++){
 int o=3*(bound(iy+j,h)*w+bound(ix+i,w));
 float a=cubic(ay-iy-j)*cubic(ax-ix-i);
 bl+=a*src[o];g+=a*src[o+1];r+=a*src[o+2];}
 dst[id*3]=bound((int)(bl+.5f),256);
 dst[id*3+1]=bound((int)(g+.5f),256);
 dst[id*3+2]=bound((int)(r+.5f),256);
 }}
