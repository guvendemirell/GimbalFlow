// Small synchronous Metal bridge for macOS. All retained objects belong to one worker.
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <dlfcn.h>
typedef void *Obj;
typedef unsigned long U;
typedef struct { U width,height,depth; } Size;
typedef struct {
  void *message;
  Obj (*selector)(const char *);
  Obj (*cls)(const char *);
  Obj device,queue,pso[2];
} Context;
#define CALL(T,receiver,sel,...) ((T (*)(Obj,Obj, ##__VA_ARGS__))c->message)(receiver,c->selector(sel)
#define GET(obj,sel) CALL(Obj,obj,sel))
#define DROP(obj) do { if(obj) { CALL(void,obj,"release")); } } while(0)
static Obj string(Context *c, const char *text) {
  return CALL(Obj,c->cls("NSString"),"stringWithUTF8String:",const char *),text);
}
void metal_end(Context *c){
  if (!c) return;
  DROP(c->pso[0]);DROP(c->pso[1]);DROP(c->queue);DROP(c->device);free(c);
}
Context *metal_begin(const char *src,char *name,U len){
  if(!dlopen("/System/Library/Frameworks/Foundation.framework/Foundation",RTLD_NOW|RTLD_GLOBAL))return NULL;
  void *lib=dlopen("/System/Library/Frameworks/Metal.framework/Metal",RTLD_NOW|RTLD_GLOBAL);
  if(!lib)return NULL;
  Obj (*make)(void)=dlsym(lib,"MTLCreateSystemDefaultDevice");
  Context *c=calloc(1,sizeof(Context));
  if(!c)return NULL;
  c->message=dlsym(RTLD_DEFAULT,"objc_msgSend");
  c->selector=dlsym(RTLD_DEFAULT,"sel_registerName");
  c->cls=dlsym(RTLD_DEFAULT,"objc_getClass");
  if(!make||!c->message||!c->selector||!c->cls){free(c);return NULL;}
  Obj pool=GET(GET(c->cls("NSAutoreleasePool"),"alloc"),"init");
  c->device=make();
  c->queue=GET(c->device,"newCommandQueue");
  Obj library=CALL(Obj,c->device,"newLibraryWithSource:options:error:",Obj,Obj,Obj),string(c,src),NULL,NULL);
  for(int i=0;i<2;i++){
    Obj f=CALL(Obj,library,"newFunctionWithName:",Obj),string(c,i?"stabilize":"predictMotion"));
    if(f)c->pso[i]=CALL(Obj,c->device,"newComputePipelineStateWithFunction:error:",Obj,Obj),f,NULL);
    DROP(f);
  }
  DROP(library);
  const char *label=CALL(const char *,GET(c->device,"name"),"UTF8String"));
  if(label)snprintf(name,len,"%s",label);
  DROP(pool);
  if(!c->queue||!c->pso[0]||!c->pso[1]){metal_end(c);return NULL;}
  return c;
}
int metal_run(Context *c,int op,U n,void *a,U as,void *b,U bs,void *out,U os,void *p,U ps){
  if(!c||op<0||op>1||!n)return 0;
  Obj pool=GET(GET(c->cls("NSAutoreleasePool"),"alloc"),"init");
  Obj cmd=GET(c->queue,"commandBuffer"), enc=GET(cmd,"computeCommandEncoder");
  Obj buffers[4]={0};
  void *data[]={a,b,NULL,p};U bytes[]={as,bs,os,ps};
  int ok=0;
  if (!enc) goto done;
  CALL(void,enc,"setComputePipelineState:",Obj),c->pso[op]);
  for(U i=0;i<4;i++){
    buffers[i]=CALL(Obj,c->device,"newBufferWithLength:options:",U,U),bytes[i],0);
    if(!buffers[i]) { CALL(void,enc,"endEncoding"));goto done; }
    if(data[i])memcpy(GET(buffers[i],"contents"),data[i],bytes[i]);
    CALL(void,enc,"setBuffer:offset:atIndex:",Obj,U,U),buffers[i],0,i);
  }
  U width=CALL(U,c->pso[op],"threadExecutionWidth"));
  if(!width){ CALL(void,enc,"endEncoding"));goto done; }
  Size grid={(n+width-1)/width,1,1},block={width,1,1};
  CALL(void,enc,"dispatchThreadgroups:threadsPerThreadgroup:",Size,Size),grid,block);
  CALL(void,enc,"endEncoding"));
  CALL(void,cmd,"commit"));CALL(void,cmd,"waitUntilCompleted"));
  if(CALL(U,cmd,"status"))==4){memcpy(out,GET(buffers[2],"contents"),os);ok=1;}
done:
  for(int i=0;i<4;i++)DROP(buffers[i]);
  DROP(pool);return ok;
}
