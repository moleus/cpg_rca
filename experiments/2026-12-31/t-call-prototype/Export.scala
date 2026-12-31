//> using scala "3.9.0"
//> using dep "io.joern::javasrc2cpg:4.0.722"
//> using dep "io.joern::flatgraph-formats:0.1.36"

import flatgraph.formats.dot.DotExporter
import io.joern.javasrc2cpg.{Config, JavaSrc2Cpg}
import io.shiftleft.semanticcpg.language.*
import io.shiftleft.codepropertygraph.generated.nodes.Method
import java.nio.file.{Files, Path}

// Whole graph, including parallel edges. Audit native pairs before DOT parsing.
@main def dump(root: String, dest: String) =
  val out = Files.createDirectories(Path.of(dest))
  val cfg = Config().withInputPath(Path.of(root).toAbsolutePath.toString).withOutputPath("")
  val cpg = new JavaSrc2Cpg().createCpgWithOverlays(cfg).get
  try
    val pairs = cpg.call.flatMap { c =>
      c._callOut.collect { case m: Method => s"${c.id}\t${m.id}" }
    }.toList.sorted
    Files.writeString(out.resolve("native.tsv"), "call\tmethod\n" + pairs.mkString("", "\n", "\n"))
    val stats = DotExporter.runExport(cpg.graph, out)
    println(s"overlays=${cpg.metaData.head.overlays.mkString(",")}")
    println(s"nodes=${stats.nodeCount} edges=${stats.edgeCount} CALL pairs=${pairs.size}")
  finally cpg.close()
