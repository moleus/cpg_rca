import java

string kind(Variable v) {
  v instanceof LocalVariableDecl and result = "local"
  or v instanceof Parameter and result = "parameter"
  or v instanceof Field and v.isStatic() and result = "static"
  or v instanceof Field and not v.isStatic() and result = "instance"
}

from Variable v, VarAccess a, string action
where
  a.getFile().getBaseName() = "BinaryInputArchive.java" and
  v = a.getVariable() and
  (a.isVarRead() and action = "read" or a.isVarWrite() and action = "write")
select kind(v), v.getName(), v.getLocation().getStartLine(),
  a.getEnclosingCallable().getName(), a.getLocation().getStartLine(),
  a.getLocation().getStartColumn(), action
