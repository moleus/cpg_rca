//> using scala "3.9.0"
//> using dep "io.joern::javasrc2cpg:4.0.722"
//> using dep "com.lihaoyi::ujson:4.4.3"

import io.joern.javasrc2cpg.{Config, JavaSrc2Cpg}
import io.shiftleft.semanticcpg.language.*
import io.shiftleft.codepropertygraph.generated.nodes.{Binding, Call, Identifier, Local, Method, MethodRef}
import java.nio.file.{Files, Path}
import ujson.{Arr, Obj}

// Read actual outgoing edges. No resolver, .callee, or traversal filling missing edges.
@main def extract(root: String, output: String) =
  val config = Config().withInputPath(Path.of(root).toAbsolutePath.toString).withOutputPath("")
  val cpg = new JavaSrc2Cpg().createCpgWithOverlays(config).get
  try
    def names(xs: Iterator[Method]) = Arr.from(xs.map(_.fullName).toList.sorted)
    // A deliberately narrow adapter for the fixture's straight-line SAM cases.
    // Require one local, exactly two identifier uses, and a direct prior assignment.
    def localRef(c: Call): Seq[String] =
      val links = for
        receiver <- c.argument.collectAll[Identifier] if receiver.argumentIndex == 0
        local <- receiver._refOut.collectAll[Local]
        uses = local._refIn.collectAll[Identifier].toList if uses.size == 2
        lhs <- uses.iterator if lhs.argumentIndex == 1
        assign <- lhs._argumentIn.collectAll[Call] if assign.name == "<operator>.assignment"
        if assign.lineNumber.exists(i => c.lineNumber.exists(i < _))
        ref <- assign.argument.collectAll[MethodRef] if ref.argumentIndex == 2
        method <- ref._refOut.collectAll[Method]
      yield method.fullName
      links.toList.distinct.sorted
    val methods = cpg.method.map { m =>
      Obj("id" -> m.fullName, "name" -> m.name, "external" -> m.isExternal,
          "abstract" -> m.modifier.modifierType.contains("ABSTRACT"))
    }.toList
    val types = cpg.typeDecl.filter(_.fullName.startsWith("probe.")).map { t =>
      val bindings = t._bindsOut.collect { case b: Binding =>
        Arr(b.name, b.signature, b.methodFullName)
      }.toList.sortBy(_.toString)
      Obj("owner" -> t.fullName, "parents" -> Arr.from(t.inheritsFromTypeFullName.sorted),
          "bindings" -> Arr.from(bindings))
    }.toList
    val calls = cpg.call.filterNot(_.name.startsWith("<")).map { c =>
      Obj("kind" -> "CALL", "line" -> c.lineNumber.getOrElse(-1),
          "name" -> c.name, "full" -> c.methodFullName, "sig" -> c.signature,
          "dispatch" -> c.dispatchType, "edges" -> names(c._callOut.collectAll[Method]),
          "contains" -> names(c._containsIn.collectAll[Method]),
          "caller" -> c.method.fullName, "localRef" -> Arr.from(localRef(c)))
    }.toList
    val refs = cpg.methodRef.map { r =>
      Obj("kind" -> "METHOD_REF", "line" -> r.lineNumber.getOrElse(-1),
          "full" -> r.methodFullName, "edges" -> names(r._refOut.collectAll[Method]))
    }.toList
    val data = Obj("overlays" -> Arr.from(cpg.metaData.head.overlays),
                   "methods" -> Arr.from(methods.sortBy(_.toString)),
                   "types" -> Arr.from(types.sortBy(_.toString)),
                   "sites" -> Arr.from((calls ++ refs).sortBy(_.toString)))
    Files.writeString(Path.of(output), ujson.write(data, indent = 2) + "\n")
  finally cpg.close()
