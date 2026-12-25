// Backward walk of the conformance programs with the data-flow engine of Joern. Round 0: data only. Later rounds: also the conditions that decide whether the
// reached code runs, in its own method and at the calls of this method.
import io.shiftleft.codepropertygraph.generated.nodes.*
import java.io.PrintWriter
import scala.collection.mutable

@main def exec(cpgs: String, marks: String, out: String, depth: Int = 8) = {
  val w = new PrintWriter(out)
  context.config.maxCallDepth = depth
  val logs = scala.io.Source.fromFile(marks).getLines().map(_.split("\t")).toList.groupBy(_(0))
  for ((name, rows) <- logs.toList.sortBy(_._1)) {
    try {
      importCpg(s"$cpgs/$name.cpg")
      val every = cpg.all.collect { case n: CfgNode => n }.toList
      // The engine does not enter a method when the call itself is one of the sources, so calls of methods with a text are not sources.
      val sources = every.filter { case c: Call => !Iterator(c).callee(NoResolve).exists(m => !m.isExternal); case _ => true }
      val seen = mutable.Set[Long]()
      def file(n: CfgNode) = n.file.name.headOption.getOrElse("?")
      var sinks: List[CfgNode] = every.collect { case c: Call if rows.exists(r => file(c).endsWith(r(1)) && c.lineNumber.contains(r(2).toInt)) => c }
        .flatMap(c => c.argument.collect { case n: CfgNode => n }.toList)
      var round = 0
      while (sinks.nonEmpty && round < 10) {
        val reached = sinks ++ sinks.iterator.reachableBy(sources.iterator).toList
        val fresh = reached.filter(n => seen.add(n.id))
        fresh.foreach(n => w.println(List("R", name, round, file(n), n.lineNumber.getOrElse(-1), n.method.name, n.method.lineNumber.getOrElse(-1), n.label).mkString("\t")))
        val calls = fresh.map(_.method).distinct.flatMap(m => Iterator(m).callIn(NoResolve).toList)
        calls.filter(c => !seen(c.id)).foreach(c => w.println(List("R", name, round + 1, file(c), c.lineNumber.getOrElse(-1), c.method.name, c.method.lineNumber.getOrElse(-1), "CALLER").mkString("\t")))
        val conditions = (fresh ++ calls).iterator.controlledBy.collect { case n: CfgNode => n }.toList
        sinks = (conditions ++ conditions.collect { case c: Call => c }.flatMap(_.argument.collect { case n: CfgNode => n }.toList)).distinct.filter(n => !seen(n.id))
        round += 1
      }
      w.println(List("DONE", name).mkString("\t"))
    } catch { case e: Throwable => w.println(List("BROKEN", name, e.toString.take(200).replace("\n", " ")).mkString("\t")) }
    w.flush()
    delete(project.name)
  }
  w.close()
}
