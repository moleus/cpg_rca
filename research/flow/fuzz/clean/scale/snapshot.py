from src.javagraph.project import Project


class Snapshot:
    def __init__(self, files):
        self.project = p = Project([(path, *parsed) for path, parsed in files])
        self.n, self.m_type, self.files = len(p.methods), p.method_type, [(path,) for path in p.paths]
        self.types = [(f, t) for t, f in enumerate(p.type_file)]

    def build(self, _):
        pass

    def m(self, m):
        d = self.project.methods[m]
        return d.owner, d.name, d.start, d.end

    def path(self, m):
        return self.project.path(m)

    def type_facts(self, t):
        return (self.project.types[t].name,)
