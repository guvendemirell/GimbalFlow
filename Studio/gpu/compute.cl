// Shared FP32 kernels for Metal and OpenCL. d contains item count, width, height and rotation flag.
#ifdef __METAL_VERSION__
#include <metal_stdlib>
using namespace metal;
#define G device
#define SLOT(i) [[buffer(i)]]
#define ID , uint idx [[thread_position_in_grid]]
#define KERNEL kernel
#define START if(idx>=d[0])return;
#else
#define G __global
#define SLOT(i)
#define ID
#define KERNEL __kernel
#define START int idx=(int)get_global_id(0); if(idx>=d[0])return;
#endif
KERNEL void predictMotion(G const float *x SLOT(0),G const float *m SLOT(1),G float *out SLOT(2),G const int *d SLOT(3) ID) {
 START
 float h[48],s=m[2832];
 for(int j=0;j<48;++j){
   float a=m[2760+j];
   for(int i=0;i<33;i++)a+=x[idx*33+i]*m[48*i+j];
   h[j]=tanh(a);
 }
 for(int j=0;j<24;++j){
   float a=m[2808+j];
   for(int i=0;i<48;++i)a+=h[i]*m[1584+24*i+j];
   s+=tanh(a)*m[2736+j];
 }
 out[idx]=s;
}
inline float dengeCubic(float t){
 t=fabs(t);return t<1.f?(1.25f*t-2.25f)*t*t+1.f:((-.75f*t+3.75f)*t-6.f)*t+3.f;
}
inline int dengeBound(int i,int n){return i<0?0:(i>=n?n-1:i);}
KERNEL void stabilize(G const unsigned char *src SLOT(0),G const float *p SLOT(1),G unsigned char *dst SLOT(2),G const int *d SLOT(3) ID){
 START
 int w=d[1],h=d[2],side=d[3],u=(int)idx%w,v=(int)idx/w;
 float x=u-.5f*(w-1),y=v-.5f*(h-1);
 float t=14.f*(side?u:v)/(side?w-1:h-1);
 int b=dengeBound((int)t,14);
 float drift=p[4+b]+(t-b)*(p[5+b]-p[4+b]);
 float ax=x*p[0]+y*p[1]+p[2]-(side?0.f:drift);
 float ay=y*p[0]-x*p[1]+p[3]-(side?drift:0.f);
 int ix=(int)floor(ax),iy=(int)floor(ay);
 float r=0,g=0,bl=0;
 for(int j=-1;j<=2;j++)for(int i=-1;i<=2;i++){
   int o=3*(dengeBound(iy+j,h)*w+dengeBound(ix+i,w));
   float a=dengeCubic(ay-iy-j)*dengeCubic(ax-ix-i);
   bl+=a*src[o];g+=a*src[o+1];r+=a*src[o+2];
 }
 dst[idx*3]=(unsigned char)dengeBound((int)(bl+.5f),256);
 dst[idx*3+1]=(unsigned char)dengeBound((int)(g+.5f),256);
 dst[idx*3+2]=(unsigned char)dengeBound((int)(r+.5f),256);
}
