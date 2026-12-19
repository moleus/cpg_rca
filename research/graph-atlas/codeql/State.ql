import java

from Field f, FieldAccess w, FieldAccess r, Callable writer, Callable reader
where
  f.getDeclaringType().fromSource() and
  f.getType() instanceof PrimitiveType and
  w = f.getAnAccess() and w.isVarWrite() and
  r = f.getAnAccess() and r.isVarRead() and
  writer = w.getEnclosingCallable() and reader = r.getEnclosingCallable() and
  writer != reader
select f.getDeclaringType().getQualifiedName(), f.getName(), writer.getName(),
  w.getLocation().getStartLine(), reader.getName(), r.getLocation().getStartLine()
