"""Small controlled snippets, passed to the static analyzer only."""
from whole.access_origins import engine, validate_slots
cases = {
    "postfix": "class A {int f(int a) { (a)++; return a; }}",
    "prefix": "class A {int f(int a) { --((a)); return a; }}",
    "compound": "class A {int f(int a) { (a)+=2; return a; }}",
    "plain": "class A {int f(int a) { (a)=2; return a; }}",
    "field": "class A {int a; void f(int a){ (this.a)++; }}",
    "normal": "class A {int f(int a) { a++; return a; }}",
    "external": "class A {void f(java.awt.Point p){ (p.x)++; }}",
    "unresolved": "class A {int f(int n) { (unknown)++; return n + absent; }}",
    "array": "class A {void f(int[] a, int i) { (a[i])++; }}",
    "shadow": "class A { int flag; void f(int flag) { (flag)++; (this.flag)++; }}",
    "lambda": "class A {java.util.function.IntUnaryOperator f() {return a -> (a)++;}}",
    "constant": "@interface A { int K=5; int f() default K+1; }",
    "annotation_external": "@interface A { int f() default Integer.MAX_VALUE-1; }",
    "annotation_literal": "@interface A { int f() default 1; }",
    "enum": "enum A { ONE, TWO; int f(){return (this == ONE)? 1 : 0;} }",
    "bound_array": "class A { int[] v; int h(int i){ (v[i])++; return v[i]; } }",
    "nested": "class A { int f(int a){ class Inner { int call(){return a+1;} } return a; } }",
    "new_array": "class A { int k; int[] f(){ return new int[]{k}; } }",
    "invocation": "class A { int k; int f(){ return Math.abs(k); } }",
    "lambda_unknown": "class A { void f() { Missing g = (x) -> x+1; } }",
    "lambda_nested": "class A { void f(int n) { Missing g = (x) -> x + n; } }",
    "lambda_typed": "class A { void f(int n) { Missing g = (int x) -> x + n; } }",
    "string_switch": 'class A { int i; int f(int n){return switch(n){case 0 -> i+1; default -> i;}; }}',
}

def measure():
    runner=engine.Worker(heap=512,cpus=2,extra=True,log_info=True)
    try:
        for name,code in cases.items():
            r=runner.run({"A.java":code.encode()}, {},lambda _:True,lambda _:None)
            validate_slots(r)
            yield name,r
    finally:
        runner.close()


if __name__=="__main__":
    assert __debug__
    for name,r in measure():
        assert not r["syntax"]
        if name=="constant":
            assert r["slotRecovered"]==r["slotSource_read_field"]==r["slot_read_simple_proof_source"]==1
            assert r["slot_read_simple_confirmed_PLUS"]==1
            continue
        if name=="annotation_external":
            assert r["slotRecovered"]==0 and r["slot_read_member_proof_noSource"]==1
            continue
        assert r["slotRecovered"]==0
        count=2 if name=="shadow" else int(name in ("postfix","prefix","compound","plain","field","external","lambda"))
        assert r["slotWrapperMethods"]==min(count,1)
        assert sum(v for k,v in r.items() if "_wrapper" in k)==count
        if name=="external":
            assert r["slot_write_member_wrapperUnbound"]==r["slot_write_member_unbound"]==1
        if name=="unresolved":
            assert r["slotMethods"]==1 and r["slot_read_simple_absent"]==2
            assert r["slot_write_simple_absent"]==1
        else:
            assert r["slotMethods"]==0
        if name in ("postfix","prefix","compound","plain","lambda","shadow"):
            assert r["slot_write_simple_wrapperBound"]==r["slot_write_simple_bound"]==1
        if name in ("field","shadow"):
            assert r["slot_write_member_wrapperBound"]==r["slot_write_member_bound"]==1
        if name=="normal":
            assert r["slot_write_simple_bound"]==1
        print(name,r["slotWrapperMethods"],r["slotMethods"],r["slotRecovered"])
    print("verified",len(cases),"static controls")
