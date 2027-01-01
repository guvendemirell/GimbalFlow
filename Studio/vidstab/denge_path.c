// Denge AI Studio 1.2, 2026. SPDX-License-Identifier: LGPL-2.1-or-later
// Denge's separable trajectory model for the unmodified vid.stab IPM solver.
#include <math.h>
#include "vidstabdefines.h"
#include "lpsolver.h"
static void *zeroes(size_t n) {return calloc(1,n);}
vs_malloc_t vs_malloc=malloc;
vs_free_t vs_free=free;
vs_zalloc_t vs_zalloc=zeroes;
int VS_OK=1,VS_ERROR=0;
#ifdef _WIN32
__declspec(dllexport)
#endif
int denge_path(int n, const double *path, const double *prior,
               const double *budget, const double *weights, double *out) {
    if (n<5 || n>1024 || !path || !prior || !budget || !weights || !out) return 0;
    const double stencil[4][4]={{1},{-1,1},{1,-2,1},{-1,3,-3,1}};
    const int terms=4*n-6;
    VSLinProg *lp=vs_lp_new("Denge",2*terms,n+terms,28*n);
    if(!lp) return 0;
    int idx=0, ok=0;
    for(int i=0;i<n;i++) {
        if(!isfinite(path[i]) || !isfinite(prior[i]) || !isfinite(budget[i]) || budget[i]<=0) goto done;
        vs_lp_set_col_bounds(lp,i,-budget[i],budget[i]);
        for(int k=0;k<4 && i+k<n;k++,idx++){
            const int slack=n+idx;
            vs_lp_set_col_bounds(lp,slack,0,VS_LP_INF);
            vs_lp_set_obj(lp,slack,weights[k]);
            double rhs=(k==0)?prior[i]:0;
            for(int j=0;j<=k;j++){
                const double a=stencil[k][j];
                rhs-=a*path[i+j];
                vs_lp_add_entry(lp,2*idx,i+j,a);
                vs_lp_add_entry(lp,2*idx+1,i+j,a);
            }
            vs_lp_add_entry(lp,2*idx,slack,1);
            vs_lp_add_entry(lp,2*idx+1,slack,-1);
            vs_lp_set_row_bounds(lp,2*idx,rhs,VS_LP_INF);
            vs_lp_set_row_bounds(lp,2*idx+1,-VS_LP_INF,rhs);
        }
    }
    if(idx!=terms || vs_lp_solve(lp,0)!=VS_OK) goto done;
    for(int i=0;i<n;i++) {
        out[i]=vs_lp_get_col_value(lp,i);
        if(!isfinite(out[i]) || fabs(out[i])>budget[i]+0.001) goto done;
    }
    ok=1;
done:
    vs_lp_free(lp);
    return ok;
}
