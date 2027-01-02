#include <cstdint>
#include <cstdio>
static void cpuid(uint32_t leaf,uint32_t sub,uint32_t &a,uint32_t &b,uint32_t &c,uint32_t &d){
  __asm__ volatile("cpuid":"=a"(a),"=b"(b),"=c"(c),"=d"(d):"0"(leaf),"2"(sub));
}
int main(){
  uint32_t a=0,b=0,c=0,d=0;
  cpuid(0,0,a,b,c,d);const uint32_t maxleaf=a;
  if(maxleaf<7){std::puts("M01_VECTOR_CPU_REFUSED");return 2;}
  cpuid(1,0,a,b,c,d);
  const bool avx=(c&(1u<<28))!=0, fma=(c&(1u<<12))!=0, f16c=(c&(1u<<29))!=0, osxsave=(c&(1u<<27))!=0, xsave=(c&(1u<<26))!=0;
  cpuid(7,0,a,b,c,d);const bool avx2=(b&(1u<<5))!=0;
  uint32_t lo=0,hi=0;
  if(osxsave&&xsave){__asm__ volatile("xgetbv":"=a"(lo),"=d"(hi):"c"(0));}
  const bool ymm=(lo&6u)==6u;
  std::printf("M01_VECTOR_CPU_GATE {\"avx\":%s,\"avx2\":%s,\"fma\":%s,\"f16c\":%s,\"osxsave\":%s,\"xsave\":%s,\"xmmYmm\":%s,\"xcr0Low\":%u}\n",avx?"true":"false",avx2?"true":"false",fma?"true":"false",f16c?"true":"false",osxsave?"true":"false",xsave?"true":"false",ymm?"true":"false",lo);
  return avx&&avx2&&fma&&f16c&&osxsave&&xsave&&ymm?0:3;
}
