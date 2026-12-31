//> using scala "3.9.0"
//> using dep "io.joern::javasrc2cpg:4.0.722"
//> using dep "com.lihaoyi::ujson:4.4.3"

import java.nio.file.{Files, Path, StandardCopyOption}
import scala.jdk.CollectionConverters.*
import io.joern.javasrc2cpg.{Config, JavaSrc2Cpg}
import io.shiftleft.semanticcpg.language.*
import io.shiftleft.codepropertygraph.generated.nodes.Method
import ujson.{Arr, Obj}

// Run on Java-only snapshots. Never call a resolver when inspecting outgoing CALLs.
def project(dir: Path, dest: Path): Unit =
  val graph = new JavaSrc2Cpg().createCpgWithOverlays(
    Config().withInputPath(dir.toString).withOutputPath("")
  ).get
  try
    val overlays = graph.metaData.head.overlays.toList
    require(overlays.contains("callgraph"))
    val members = graph.method.filter(m => !m.isExternal && m.lineNumber.isDefined).toList
    val methods = members.map { m =>
      val filename = dir.relativize(dir.resolve(m.filename)).toString
      Arr(m.fullName, filename, m.lineNumber.get, m.name)
    }
    val calls = graph.call.filterNot(_.name.startsWith("<")).flatMap { call =>
      val caller = call.method.fullName
      val out = call._callOut.collect { case m: Method if !m.isExternal => m.fullName }.toList
      val key = call.methodFullName
      Iterator.single(Arr(caller, key, Arr.from(out.distinct.sorted)))
    }.toList
    val json = Obj("overlays" -> Arr.from(overlays),
                   "methods" -> Arr.from(methods.sortBy(_.toString)),
                   "calls" -> Arr.from(calls.sortBy(_.toString)))
    val temp = dest.resolveSibling(dest.getFileName.toString + ".part")
    Files.writeString(temp, ujson.write(json))
    Files.move(temp, dest, StandardCopyOption.ATOMIC_MOVE)
    println(s"${dir.getFileName}  ${methods.size} methods  ${calls.size} calls")
  finally graph.close()

@main def extract(root: String, output: String) =
  val source = Path.of(root).toAbsolutePath
  val out = Files.createDirectories(Path.of(output))
  val dirs = Files.list(source)
  try
    for p <- dirs.iterator.asScala.toList.sorted if Files.isDirectory(p) do
      val file = out.resolve(p.getFileName.toString + ".json")
      if !Files.exists(file) then project(p, file)
  finally dirs.close()
