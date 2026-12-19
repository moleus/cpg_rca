import subprocess
from .data import root
from .report import by_key, save
from .variables import Graph, effects
from .variable_inputs import base
from .field_audit import descriptions
from pathlib import Path


def setup(folder, sha):
    folder.mkdir(parents=True, exist_ok=True)
    k = "org.apache.wicket."
    table = k + "extensions.markup.html.repeater.data.table."
    stubs = {
        k
        + "Component": "class Component { private final String id; public Component(String id){this.id=id;} public String getId(){return id;} public void render(){} }",
        k + "model.IModel": "interface IModel<T> {}",
        k + "markup.IMarkupFragment": "interface IMarkupFragment {}",
        table + "DataTable": "class DataTable<T> {}",
        k
        + "markup.html.panel.Panel": "class Panel extends org.apache.wicket.Component { public Panel(String id,Object model){super(id);} }",
        k
        + "markup.html.WebMarkupContainer": """class WebMarkupContainer extends org.apache.wicket.Component {
            protected final java.util.List<org.apache.wicket.Component> children = new java.util.ArrayList<>();
            protected boolean development;
            public WebMarkupContainer(String id,Object... options){super(id);}
            protected void onRender(){}
            protected void onBeforeRender(){}
            public WebMarkupContainer getApplication(){return this;}
            public boolean usesDevelopmentConfig(){return development;}
            public java.util.Iterator<org.apache.wicket.Component> iterator(){return children.iterator();}
            public org.apache.wicket.markup.IMarkupFragment getMarkup(org.apache.wicket.Component... children){return null;}
            public org.apache.wicket.markup.IMarkupFragment getMarkup(org.apache.wicket.Component child){return null;}
        }""",
        "org.slf4j.Logger": "interface Logger { void warn(String message); }",
        "org.slf4j.LoggerFactory": """class LoggerFactory {
            public static String message;
            public static StackTraceElement[] frames;
            public static Logger getLogger(Class<?> type){return s -> {message=s;frames=Thread.currentThread().getStackTrace();};}
        }""",
    }
    for f, code in stubs.items():
        package, name = f.rsplit(".", 1)
        (folder / (name + ".java")).write_text(
            "package " + package + "; public " + code + "\n"
        )
    for path in [
        "wicket-extensions/src/main/java/org/apache/wicket/extensions/markup/html/repeater/data/table/AbstractToolbar.java",
        "wicket-core/src/main/java/org/apache/wicket/markup/repeater/AbstractRepeater.java",
    ]:
        (folder / Path(path).name).write_bytes(
            subprocess.check_output(
                ["git", "-C", root / "wicket.git", "show", sha + ":" + path]
            )
        )
    subprocess.run(
        [
            "javac",
            "-proc:none",
            "-g",
            "-d",
            folder,
            *sorted(folder.glob("*.java")),
            "runtime/ToolbarProbe.java",
        ],
        check=True,
    )


def main():
    key = "WICKET-3387"
    desc = descriptions({key})[key]
    assert all(f"non-safe child id of $toolbar${n}." in desc for n in (0, 2))
    refs = by_key("fourth-pairs")[key]
    rows = []
    for rev in ("parent", "fix"):
        folder = root / "toolbar" / rev
        setup(folder, refs[rev])
        outputs = [
            subprocess.check_output(
                [
                    "java",
                    "-cp",
                    folder,
                    "org.apache.wicket.markup.repeater.ToolbarProbe",
                ],
                text=True,
            )
            for i in range(3)
        ]
        assert outputs[0] == outputs[1] == outputs[2]
        for line in outputs[0].splitlines():
            index, mode, dev, child, warn = line.split("\t")
            prefix = mode == "prefix" or (mode == "toolbar" and rev == "parent")
            assert child == ("$toolbar$" if prefix else "") + index
            assert (warn == "true") == (prefix and dev == "true")
            rows.append(
                dict(
                    revision=rev,
                    sha=refs[rev],
                    index=index,
                    mode=mode,
                    development=dev,
                    child=child,
                    warning=warn,
                )
            )
    assert len(rows) == 36
    save("toolbar", rows)
    g = Graph(base / "ancestors" / key)

    def get(file, line, kind, name):
        return next(
            n.id
            for n in g.nodes.values()
            if n.file.endswith("/" + file + ".java")
            and (n.line, n.kind, n.name) == (line, kind, name)
        )

    warn = get("AbstractRepeater", 130, "call", "warn")
    search = g.search([warn], effects, True, 24)
    witnesses = []
    for kind, name in [
        ("read", "counter"),
        ("write", "counter"),
        ("literal", "STRING_LITERAL"),
    ]:
        i = get("AbstractToolbar", 48, kind, name)

        def label(i):
            n = g.nodes[i]
            return f"{Path(n.file).name}@{n.line}.{n.column}/{n.kind}/{n.name}"

        path = search[i]
        assert {"transform", "argument", "use", "store", "load", "return"} <= {
            r for j, r in path
        }
        witnesses.append(
            dict(
                kind=kind,
                edges=len(path),
                trace=label(i)
                + "".join(" -" + r + "-> " + label(j) for j, r in reversed(path)),
            )
        )
    save("toolbar-paths", witnesses)


if __name__ == "__main__":
    main()
