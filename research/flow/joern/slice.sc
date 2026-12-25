// Conformance programs and the data-flow engine of Joern: does a value from the marked method reach the arguments of the log line. "data": the engine alone.
// "conditions": it may also reach a condition that decides whether code on the way runs, in its own method or at a call of this method.
import io.shiftleft.codepropertygraph.generated.nodes.*
import java.io.PrintWriter
import scala.collection.mutable

@main def exec(cpgs: String, marks: String, out: String, depth: Int = 8) = {
  val w = new PrintWriter(out)
  context.config.maxCallDepth = depth
  val programs = scala.io.Source.fromFile(marks).getLines().map(_.split("\t")).toList.groupBy(_(0))
  for ((name, rows) <- programs.toList.sortBy(_._1)) {
    try {
      importCpg(s"$cpgs/$name.cpg")
      val every = cpg.all.collect { case n: CfgNode => n }.toList
      def in(n: CfgNode, r: Array[String]) =
        n.file.name.headOption.exists(f => f == r(2) || f.endsWith("/" + r(2))) && n.lineNumber.exists(l => l >= r(4).toInt && l <= r(5).toInt)
      def arguments(c: Call): List[CfgNode] = c.argument.collect { case n: CfgNode => n }.toList
      val logs = rows.filter(_(1) == "LOG")
      val first: List[CfgNode] = every.collect { case c: Call if logs.exists(r => in(c, Array(r(0), r(1), r(2), r(3), r(3), r(3)))) => c }.flatMap(arguments).distinct
      // The engine does not go on from a node that is a source into the called method, so nodes on the border of a method are not sources here.
      val inner = every.filter {
        case c: Call => !Iterator(c).callee(NoResolve).exists(m => !m.isExternal)
        case _: MethodReturn | _: Return | _: Method => false
        case _ => true
      }
      val seen = mutable.Set[Long]()
      var sinks: List[CfgNode] = first
      var all: List[CfgNode] = first
      var round = 0
      while (sinks.nonEmpty && round < 10) {
        val fresh: List[CfgNode] = (sinks ++ sinks.iterator.reachableBy(inner.iterator).toList).filter(n => seen.add(n.id))
        val calls: List[Call] = fresh.map(_.method).distinct.flatMap(m => Iterator(m).callIn(NoResolve).toList)
        val run: List[CfgNode] = fresh ++ calls
        val conditions: List[CfgNode] = run.iterator.controlledBy.collect { case n: CfgNode => n }.toList
        sinks = (conditions ++ conditions.collect { case c: Call => c }.flatMap(arguments)).distinct.filter(n => !seen(n.id))
        all = (all ++ sinks).distinct
        round += 1
      }
      for (r <- rows if r(1) != "LOG") {
        val sources = every.filter(n => in(n, r))
        val data = sources.exists(first.contains) || first.iterator.reachableBy(sources.iterator).nonEmpty
        val more = data || sources.exists(all.contains) || all.iterator.reachableBy(sources.iterator).nonEmpty
        w.println(List("MARK", name, r(1), r(2), r(3), data, more).mkString("\t"))
      }
      w.println(List("DONE", name).mkString("\t"))
    } catch { case e: Throwable => w.println(List("BROKEN", name, e.toString.take(200).replace("\n", " ")).mkString("\t")) }
    w.flush()
    delete(project.name)
  }
  w.close()
}
