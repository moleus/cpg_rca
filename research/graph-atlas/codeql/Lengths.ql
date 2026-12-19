import java
import semmle.code.java.dataflow.DataFlow

predicate archive(Expr e) {
  e.getFile().getBaseName() = "BinaryInputArchive.java"
}

module Trace implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node node) {
    exists(Expr e |
      e = node.asExpr() and archive(e) and
      (
        e.(MethodCall).getMethod().getName() = "readInt" or
        e.(FieldAccess).getField().isStatic() and e.getLocation().getStartLine() = 78 or
        e.(MethodCall).getMethod().getName() = "getInteger"
      )
    )
  }

  predicate isSink(DataFlow::Node node) {
    exists(VarAccess a |
      a = node.asExpr() and archive(a) and a.isVarRead() and
      a.getLocation().getStartLine() in [42, 46, 78, 116, 127, 165, 166]
    )
  }
}

module TraceFlow = DataFlow::Global<Trace>;

from DataFlow::Node src, DataFlow::Node dst, string kind
where
  Trace::isSource(src) and Trace::isSink(dst) and src != dst and
  (
    DataFlow::localFlow(src, dst) and kind = "local"
    or TraceFlow::flow(src, dst) and kind = "global"
  )
select kind, src.getLocation().getStartLine(), src.getLocation().getStartColumn(),
  dst.asExpr().(VarAccess).getVariable().getName(),
  dst.getLocation().getStartLine(), dst.getLocation().getStartColumn()
