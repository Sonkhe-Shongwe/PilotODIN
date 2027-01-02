"""Pairwise correlation is computed locally on eligible non-ID columns."""
import pandas as pd
from backend import analytics

def test_correlations_support_pearson_and_spearman():
    frame=pd.DataFrame({"TransactionID":["x1","x2","x3","x4","x5"],
                        "Amount":[1,2,3,4,5],"Units":[10,20,30,40,50],"Constant":[2]*5})
    for method in ("pearson","spearman"):
        result=analytics.correlation(frame,3,method)
        assert "TransactionID" not in result["columns"]
        assert result["version"]==3
        perfect=next(x for x in result["cells"] if x["x"]=="Amount" and x["y"]=="Units")
        assert perfect["r"]==1 and perfect["n"]==5
        constant=next(x for x in result["cells"] if x["x"]=="Amount" and x["y"]=="Constant")
        assert constant["r"] is None

def test_correlations_use_pairwise_valid_counts_and_reject_unknown_method():
    frame=pd.DataFrame({"A":[1,2,3,4],"B":[1,None,3,4]})
    result=analytics.correlation(frame,0,"pearson")
    point=next(x for x in result["cells"] if x["x"]=="A" and x["y"]=="B")
    assert point["n"]==3
    try:
        analytics.correlation(frame,0,"malicious")
    except ValueError as exc:
        assert "Pearson" in str(exc)
    else:
        raise AssertionError("Invalid method was accepted")

def _cell(result,x,y):
    return next(c for c in result["cells"] if c["x"]==x and c["y"]==y)


def _independent_rank_correlation(x,y):
    """Independent average-tie ranks and stdlib Pearson, after finite pairing."""
    import math
    import statistics
    pairs=[(a,b) for a,b in zip(x,y)
           if a is not None and b is not None and math.isfinite(a) and math.isfinite(b)]
    n=len(pairs)
    if n<3:
        return None,n
    a,b=zip(*pairs)
    if len(set(a))<2 or len(set(b))<2:
        return None,n
    def ranks(values):
        ordered=sorted(values)
        return [1+(ordered.index(v)+len(ordered)-1-ordered[::-1].index(v))/2
                for v in values]
    return round(statistics.correlation(ranks(a),ranks(b)),5),n


def test_spearman_average_ties_nonlinear_and_pairwise_reference():
    import math
    columns={"A":[1,1,3,4,5,8,None,9,math.inf],
             "B":[8,6,6,1,4,2,7,None,4],
             "C":[1,1,9,16,25,64,81,100,121],
             "Constant":[2]*9,"Sparse":[1,None,None,None,2,None,None,None,None],
             "TransactionID":list(range(9)),"Flag":[True,False,True]*3}
    result=analytics.correlation(pd.DataFrame(columns),9,"spearman")
    assert result["version"]==9 and result["method"]=="spearman"
    assert result["columns"]==["A","B","C","Constant","Sparse"]
    for x in result["columns"]:
        for y in result["columns"]:
            expected,n=_independent_rank_correlation(columns[x],columns[y])
            assert _cell(result,x,y)=={"x":x,"y":y,"r":expected,"n":n}
    assert _cell(result,"A","B")["r"]==-0.77941
    assert _cell(result,"A","C")["r"]==1.0


def test_spearman_float_conversion_and_no_stats_import():
    import builtins
    from unittest.mock import patch
    original_import=builtins.__import__
    attempted=[]
    def guard(name,*args,**kwargs):
        if name=="scipy" or name.startswith("scipy."):
            attempted.append(name)
            raise AssertionError("Unexpected stats dependency")
        return original_import(name,*args,**kwargs)
    frame=pd.DataFrame({"A":[4,2,2,1],"B":[1,2,3,4]})
    with patch("builtins.__import__",guard):
        result=analytics.correlation(frame,0,"spearman")
    assert not attempted
    expected,n=_independent_rank_correlation([4,2,2,1],[1,2,3,4])
    assert _cell(result,"A","B")=={"x":"A","y":"B","r":expected,"n":n}
    # Existing pandas correlation converts to float64; preserve its rank ties.
    hi=2**53
    large=pd.DataFrame({"A":[hi,hi+1,hi+2,hi+4],"B":[4,3,2,1]})
    expected,n=_independent_rank_correlation(list(map(float,large["A"])),list(map(float,large["B"])))
    assert _cell(analytics.correlation(large,0,"spearman"),"A","B")=={"x":"A","y":"B","r":expected,"n":n}


def test_spearman_pearson_unchanged_and_empty():
    frame=pd.DataFrame({"A":[1,2,3,4],"B":[1,4,9,16]})
    result=analytics.correlation(frame,0,"pearson")
    assert _cell(result,"A","B")["r"]==round(float(frame["A"].corr(frame["B"],method="pearson")),5)
    assert _cell(analytics.correlation(frame,0,"spearman"),"A","B")["r"]==1.0
    empty=analytics.correlation(pd.DataFrame({"A":[1,2],"ID":[1,2]}),7,"spearman")
    assert empty["columns"]==["A"] and empty["cells"]==[] and empty["version"]==7


if __name__=="__main__":
    for test in (test_correlations_support_pearson_and_spearman,
                 test_correlations_use_pairwise_valid_counts_and_reject_unknown_method,
                 test_spearman_average_ties_nonlinear_and_pairwise_reference,
                 test_spearman_float_conversion_and_no_stats_import,
                 test_spearman_pearson_unchanged_and_empty):
        test()
    print("RAPID_SMOKE_SPEARMAN_SOURCE_FIXTURES_PASS 5",flush=True)
