from .variables import build, identity, effects
from .report import read, save
from .data import root


def main():
    rows = []
    for rev in ("parent", "fix"):
        g = build(root / "persist" / rev, root / "vars")
        assert g.errors == 0

        def select(kind, method, name):
            return g.locate(file="Config.java", kind=kind, method=method, name=name)

        param = select("parameter", "<init>", "properties")
        dest = select("read", "writeObject", "properties")
        ctor = select("write", "<init>", "properties")
        restore = select("write", "readObject", "properties")
        assert (
            g.nodes[dest].declaration
            == g.nodes[ctor].declaration
            == g.nodes[restore].declaration
        )
        assert g.nodes[g.nodes[dest].declaration].kind == "instance"
        assert param != g.nodes[dest].declaration
        controls = [r for r in read("observed-paths") if r["revision"] == rev]
        assert len(controls) == 6
        for start, label in [
            (param, "constructor_input"),
            (ctor, "constructor_write"),
            (restore, "restore_write"),
        ]:
            route = g.search([start], identity).get(dest)
            any_path = g.search([start], effects).get(dest)
            assert bool(route) == (rev == "parent" or start != param)
            assert any_path

            def step(i):
                n = g.nodes[i]
                return f"{n.method}@{n.line}.{n.column}/{n.kind}/{n.name}"

            rows.append(
                dict(
                    revision=rev,
                    source=label,
                    identity_path=int(bool(route)),
                    jvm_input_aliases=sum(r["same_object"] == "true" for r in controls),
                    jvm_trials=len(controls),
                    trace=step(start)
                    + "".join(
                        " -" + edge + "-> " + step(j) for j, edge in (route or any_path)
                    ),
                )
            )
    save("variable-state", rows)


if __name__ == "__main__":
    main()
