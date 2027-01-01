// Finder entry point, independent of the bundle's install location.
#include <mach-o/dyld.h>
#include <unistd.h>
#include <stdlib.h>
#include <string.h>
#include <limits.h>
#include <stdio.h>
int main(int argc,char **argv){
  uint32_t n=PATH_MAX;
  char me[PATH_MAX],exe[PATH_MAX],entry[PATH_MAX];
  if(_NSGetExecutablePath(me,&n))return 1;
  char *end=strrchr(me,'/');
  if(!end)return 1;
  *end='\0';
  if(snprintf(exe,sizeof exe,"%s/../Resources/Studio/python/bin/python3.12",me)>=PATH_MAX||
     snprintf(entry,sizeof entry,"%s/../Resources/Studio/start.py",me)>=PATH_MAX)return 1;
  char **args=calloc(argc+6,sizeof(char*));
  if(!args)return 1;
  args[0]=exe;args[1]="-I";args[2]="-B";args[3]="-X";args[4]="utf8";args[5]=entry;
  for(int i=1;i<argc;i++)args[i+5]=argv[i];
  execv(exe,args);perror("GimbalFlow");return 1;
}
