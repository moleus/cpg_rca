import java
import semmle.code.java.dataflow.DataFlow

module Limits implements DataFlow::ConfigSig {
  predicate isSource(DataFlow::Node node) {
    exists(Constructor c |
      c.getDeclaringType().hasQualifiedName("org.apache.jute", "BinaryInputArchive") and
      node.asParameter() = c.getAParameter()
    )
  }

  predicate isSink(DataFlow::Node node) {
    exists(FieldAccess a |
      a.getEnclosingCallable().getName() = "checkLength" and
      a.getEnclosingCallable().getDeclaringType().hasQualifiedName("org.apache.jute", "BinaryInputArchive") and
      a.isVarRead() and node.asExpr() = a
    )
  }
}

module Transfer = DataFlow::Global<Limits>;

from DataFlow::Node source, DataFlow::Node sink
where Transfer::flow(source, sink)
select source.asParameter().getName(), source.getLocation().getStartLine(),
  sink.asExpr().(FieldAccess).getField().getName(), sink.getLocation().getStartLine()
