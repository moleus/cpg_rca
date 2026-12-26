"""Overloads and overrides: which methods with one name can take the arguments, and which declaration replaces another one."""

from .expressions import NULL, UNKNOWN
from .java import BOXES, FINAL, WIDER
from .jdk import simple
from .names import LAMBDA, Typed
from .values import METHOD_REFERENCE

NO, BY_BOXING, MAYBE, YES = range(4)            # can a parameter take an argument
PRIMITIVE_PARENTS = ("Number", "Comparable", "Serializable")
ARRAY_PARENTS = ("Cloneable", "Serializable")
MARKERS = ("Serializable", "Cloneable", "RandomAccess")     # a library class can have them, and the table does not know that class


def last_name(name):
    """java.util.List is List, Map.Entry stays."""
    return simple(name) if name[:1].islower() else name


class Overloads:
    def __init__(self, types):
        self.types, self.names, self.project = types, types.names, types.project
        self._overrides = {}

    # ---------- arguments ----------
    def suits(self, m, call, found):
        """Can at least one of the methods take the arguments?"""
        if call.name == METHOD_REFERENCE:
            return True
        given = self.types.jdk.arguments(m, call)
        return any(self._rank(m, call, given, x) for x in found)

    def fitting(self, m, call, found):
        """Of the methods with one name those that accept the arguments; the most specific one when the types of all arguments are known."""
        methods = self.project.methods
        always = [x for x in found if methods[x].is_initializer]
        if always:
            return always + self.fitting(m, call, [x for x in found if x not in always])
        if len(found) < 2 or call.name == METHOD_REFERENCE or len({methods[x].params for x in found}) < 2:
            return found
        given = self.types.jdk.arguments(m, call)
        ranks = {x: rank for x in found if (rank := self._rank(m, call, given, x))}
        if not ranks:
            return found
        if not all(g.name or shape == NULL for g, shape in zip(given, call.arg_shapes)):
            return list(ranks)
        best = max(ranks.values())
        fit = [x for x, rank in ranks.items() if rank == best]
        return [x for x in fit if not any(self._more_specific(y, x) for y in fit if y != x)] or fit

    def fitting_in_each_class(self, m, call, found):
        """The object can be of any of the classes: the most specific overload is chosen inside one class, not between classes."""
        classes = {}
        for x in found:
            classes.setdefault(self.project.method_type[x], []).append(x)
        return [x for own in classes.values() for x in self.fitting(m, call, own)]

    def _rank(self, m, call, given, target):
        """NO when the method cannot take the arguments, YES when it surely can."""
        decl, n = self.project.methods[target], len(call.arg_shapes)
        params = decl.params
        if len(params) == n:
            rank = min((self._accepts(m, *x, target) for x in zip(call.arg_shapes, given, params)), default=YES)
            if rank or not decl.is_varargs:
                return rank
        if not decl.is_varargs or n < len(params) - 1:
            return NO
        fixed = len(params) - 1
        spread = params[:fixed] + (params[-1][:-2],) * (n - fixed)
        return min([BY_BOXING] + [self._accepts(m, *x, target) for x in zip(call.arg_shapes, given, spread)])

    def _more_specific(self, a, b):
        """Is every parameter of a a proper subtype of the parameter of b, or the same?"""
        project = self.project
        params_a, params_b = project.methods[a].params, project.methods[b].params
        if len(params_a) != len(params_b) or params_a == params_b:
            return False
        t_a, t_b = project.method_type[a], project.method_type[b]
        return all(x == y or self._accepts(a, UNKNOWN, Typed(x, (), t_a), y, b) == YES and self._accepts(b, UNKNOWN, Typed(y, (), t_b), x, a) != YES
                   for x, y in zip(params_a, params_b))

    def _accepts(self, m, shape, given, param, target):
        """Can the parameter of the target take an argument of method m: NO, BY_BOXING, MAYBE or YES."""
        name, _, scope = given
        if shape == NULL:
            return NO if param in WIDER else YES
        bounds = self.names.bounds(name, scope, m) if name and scope >= 0 and not name.endswith("]") else None
        if bounds and bounds[0] not in ("Object", name) and name != param:
            name = bounds[0]                                # the argument is at least its bound
        if not name or name == LAMBDA:
            is_code = name == LAMBDA or shape[0] == "lambda"
            return NO if is_code and (param in WIDER or param in FINAL or param.endswith("[]")) else MAYBE
        name, param = last_name(name), last_name(param)
        if param == name and (name in WIDER or name in FINAL):
            return YES
        t_target = self.project.method_type[target]
        bounds = self.names.bounds(param, t_target, target)
        if param == "Object" or bounds and not param.endswith("[]"):
            if param != "Object" and bounds != ("Object",) and name not in WIDER:
                return YES if any(x == param or self._accepts(m, shape, given, x, target) for x in bounds) else NO
            return BY_BOXING if name in WIDER else YES
        if name in WIDER:
            return YES if param in WIDER[name] else BY_BOXING if BOXES.get(param) == name or param in PRIMITIVE_PARENTS else NO
        if param in WIDER:
            if name in BOXES and (BOXES[name] == param or param in WIDER[BOXES[name]]):
                return BY_BOXING
            return MAYBE if self.names.bounds(name, scope, m) else NO
        if name in FINAL:
            return YES if param in FINAL[name] else NO
        if name.endswith("[]") or param.endswith("[]"):
            return self._accepts_array(m, shape, name, scope, param, target)
        return self._accepts_object(m, name, scope, param, t_target)

    def _accepts_array(self, m, shape, name, scope, param, target):
        if name.endswith("[]") and param.endswith("[]"):
            x, y = name[:-2], param[:-2]
            if x in WIDER or y in WIDER:
                return YES if x == y else NO
            return self._accepts(m, shape, Typed(x, (), scope), y, target)
        if name == "Object" or self.names.bounds(name, scope, m):
            return MAYBE
        return YES if param in ARRAY_PARENTS else NO

    def _accepts_object(self, m, name, scope, param, t_target):
        """Both are classes: of the project, where the supertypes are known, or of a library."""
        names, usual_supers = self.names, self.names.jdk.usual_supers
        given, wanted, wanted_name = names.class_named(name, scope, m), self.project.resolve(param, t_target), simple(param)
        if given >= 0 and wanted >= 0:
            return YES if wanted in self.project.ancestors[given] else NO
        if given >= 0:
            supers = names.library_supers[given]
            if wanted_name in supers:
                return YES
            all_known = wanted_name not in MARKERS and all(usual_supers(x) is not None for x in supers)
            return NO if param in FINAL or all_known else MAYBE
        if names.bounds(name, scope, m):
            return MAYBE
        full, own_supers = names.jdk_name(name, scope), usual_supers(simple(name))
        if wanted >= 0:
            return MAYBE if own_supers is None else NO
        full_wanted = names.jdk_name(param, t_target) if full else None
        if full_wanted:
            return YES if names.jdk.is_subtype(full, full_wanted) else NO
        if simple(name) == wanted_name or wanted_name in (own_supers or ()):
            return YES
        return NO if param in FINAL or simple(name) == "Object" or own_supers is not None and usual_supers(wanted_name) is not None else MAYBE

    # ---------- overrides ----------
    def overrides(self, upper, lower):
        """Does the lower method override the upper one, or repeat it?"""
        params, others = self.project.methods[upper].params, self.project.methods[lower].params
        if len(params) != len(others):
            return False
        if not params:
            return True
        if self.project.method_type[upper] == self.project.method_type[lower]:
            return params == others
        key = (upper, lower)
        if key not in self._overrides:
            self._overrides[key] = self._replaces(upper, lower, params, others)
        return self._overrides[key]

    def _replaces(self, upper, lower, a, b):
        project, bounds = self.project, self.names.bounds
        t_upper, t_lower = project.method_type[upper], project.method_type[lower]
        for x, y in zip(a, b):
            t_x, t_y = project.resolve(x, t_upper), project.resolve(y, t_lower)
            if t_x >= 0 and t_y >= 0 and t_x != t_y and not bounds(x, t_upper, upper) and not bounds(y, t_lower, lower):
                return False                                # one.Event and two.Event
        filled = self._fills_variables(upper, lower, a, b)
        if filled is not None:
            return filled
        plain = lambda m: [simple(p) for p in project.methods[m].params]
        a, b, name = plain(upper), plain(lower), project.methods[upper].name
        if a == b:
            return True
        if not all(x == y or x not in WIDER and y not in WIDER and (bounds(x, t_upper, upper) or bounds(y, t_lower, lower)) for x, y in zip(a, b)):
            return False
        # A type variable fits everything: an exact match with another overload is the better answer.
        others = lambda t, m: [plain(x) for x in project.own_methods[t].get(name, ()) if x != m]
        return b not in others(t_upper, upper) and a not in others(t_lower, lower)

    def _fills_variables(self, upper, lower, a, b):
        """JLS 8.4.2: where the upper method has a type variable of its class, the lower one has what its class puts there. None: that does not decide it."""
        t_upper, t_lower, names = self.project.method_type[upper], self.project.method_type[lower], self.names
        last = lambda x: simple(x.rstrip("[]"))
        found = None
        for x, y in zip(a, b):
            variable = x.rstrip("[]")
            is_variable = variable not in self.project.methods[upper].type_params and names.bounds(variable, t_upper)
            if not is_variable or names.class_named(variable, t_upper) == t_upper:
                if last(x) != last(y):
                    return None
                continue
            put = self.types.variable_in_subclass(variable, t_lower, t_upper)
            if not put or not put.name or names.bounds(put.name, put.scope, lower):
                return None
            if last(put.name) != last(y):
                return False
            found = True
        return found
