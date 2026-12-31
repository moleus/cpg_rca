"""Static reference independent of B, J and AH. Only intended for this panel."""
from dataclasses import dataclass
from functools import lru_cache

from javalang import parse, tokenizer, tree
from inputs import check


@dataclass(frozen=True)
class Decl:
    signature: tuple
    key: tuple
    body: tuple
    local: bool
    start: int


@lru_cache(maxsize=256)
def declarations(path, src):
    ast = parse.parse(src)
    words = list(tokenizer.tokenize(src))
    positions = {t.position: i for i, t in enumerate(words)}
    result = []
    kinds = (tree.MethodDeclaration, tree.ConstructorDeclaration)
    for parents, node in ast:
        if not isinstance(node, kinds) or node.body is None:
            continue
        owner = tuple(p.name for p in parents if isinstance(p, tree.TypeDeclaration))
        local = any(isinstance(p, kinds + (tree.ClassCreator, tree.EnumConstantDeclaration))
                    for p in parents)
        args = tuple((str(p.type), p.varargs) for p in node.parameters)
        sig = (owner, type(node).__name__, node.name, args)
        # Find opening brace after the balanced formal parameter list.
        start = positions[node.position]
        i = next(i for i in range(start, len(words)-1)
                 if words[i].value == node.name and words[i+1].value == '(') + 1
        depth = 1
        while depth:
            i += 1
            depth += (words[i].value == '(') - (words[i].value == ')')
        i = next(j for j in range(i+1, len(words)) if words[j].value == '{')
        end, depth = i, 1
        while depth:
            end += 1
            depth += (words[end].value == '{') - (words[end].value == '}')
        key = (path, words[end].position.line, node.name)
        result.append(Decl(sig, key, tuple(w.value for w in words[i+1:end]), local,
                           node.position.line))
    return result


def compare(case):
    # No use of prior labels or mapper output. Includes originally unlabelled methods.
    states = {}
    new_methods = 0
    for path, src in case.before.items():
        old = declarations(path, src)
        new = declarations(path, case.after[path])
        released = declarations(path, case.transition[path]) if case.transition else new
        new_methods += sum(all(d.signature != e.signature for e in old) for d in new)
        for decl in old:
            key = decl.key
            check(key not in states, 'nonunique reference key')
            a, b, r = [[d for d in items if d.signature == decl.signature]
                       for items in (old, new, released)]
            if any(d.body == decl.body for d in b):
                status = 'unchanged'
            elif not b:
                # Manual panel review: disappearance or signature drift with a new helper.
                status = 'signature_split' if any(d.signature[0:3] == decl.signature[0:3]
                                                  for d in new) else 'removed'
            elif len(a) != 1 or len(b) != 1 or len(r) != 1 or decl.local:
                status = 'identity_unknown'
            elif any(decl.start < d.start and d.key[1] < key[1] for d in old):
                status = 'nested_review'
            else:
                tokens = iter(b[0].body)
                status = 'insertion' if all(x in tokens for x in decl.body) else 'direct'
            states[key] = status
    return states, new_methods
