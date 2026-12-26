def possible(graph, roots, absent, seen=()):
    return graph.pruning.may_have_run(roots, absent, seen)
