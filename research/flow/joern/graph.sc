// Methods and call edges of every graph in a directory, as Joern builds them.
import io.shiftleft.codepropertygraph.generated.nodes.*
import java.io.{File, PrintWriter}

@main def exec(cpgs: String, out: String) = {
  val w = new PrintWriter(out)
  for (f <- new File(cpgs).listFiles.sortBy(_.getName) if f.getName.endsWith(".cpg")) {
    val name = f.getName.dropRight(4)
    importCpg(f.getPath)
    cpg.method.foreach { m =>
      w.println(List("M", name, m.id, m.name, m.filename, m.lineNumber.getOrElse(-1), m.lineNumberEnd.getOrElse(-1), m.isExternal, m.fullName).mkString("\t"))
    }
    cpg.call.foreach { c =>
      Iterator(c).callee(NoResolve).foreach { t => w.println(List("C", name, c.method.id, t.id, c.lineNumber.getOrElse(-1)).mkString("\t")) }
    }
    cpg.methodRef.foreach { r =>
      r._refOut.foreach { case t: Method => w.println(List("L", name, r.method.id, t.id, r.lineNumber.getOrElse(-1)).mkString("\t")); case _ => }
    }
    w.flush()
    delete(project.name)
  }
  w.close()
}
