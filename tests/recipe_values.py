"""A recipe's text as values, for goldens that hold numbers within a tolerance, not incidental structure (#819, as
#796 did for the Fit lines window's goldens; the owner, 2026-12-18: "Goldens hold numbers within a tolerance, not
incidental structure").

``calls(script)`` parses a recipe with ``ast``: each call by its dotted name ('exp.gid', 'GIDParams', 'gid.save'), as
its positional arguments and its keyword arguments, literal values as Python values; an argument that is no literal
is written as a marker string: '<call GIDParams>' for a call (so that the call it names must be there too), the
argument's source otherwise. A name called twice is written 'name#2' the second time, so that no call is lost.

``skeleton(script)`` is what a recipe needs to remake (lss_core.live.parse) and to run, apart from its keyword
arguments: its statements in order, each with its kind, its assignment targets, its imports (module and names), the
dotted name of the function it calls, the number of positional arguments and their literal values (a call among them
by its own skeleton), and any if/for/with/while/try around it with its header. Review H1 of #819: a dropped import,
a renamed target, a reordered statement or a call left unassigned changes it.

``parse(script)`` is both made JSON-ready, as the goldens store them: {'statements': skeleton, 'calls': {name + '()':
{'args': [...], 'kw': {...}}}}, tuples as lists, dict keys as text (a dict keyed by numbers, such as exp.gid's
``points``, is checked with its real keys by the test that is about it). The '()' ends each call's key so that a
call's own name never reads as the keyword arguments' path (``held``).

``held(where)`` says whether a dict at path ``where`` (as the goldens' comparisons name it) lies inside a call's
keyword arguments, the path's segment '().kw': such a dict (the keyword arguments themselves, GIDParams' and
FitOptions' fields, monitor_doubt, errors) is compared on the keys the golden holds, so that in the parsed values a
new keyword or field passes and a lost one fails. Every other dict, the skeleton and the calls and each call's two
parts among them, keeps its exact key set. A recipe that is not Python, or holds a literal Python cannot evaluate
(a dict with an unhashable key), fails with an AssertionError that says so."""
import ast
import re

_HELD = re.compile(r'\(\)\.kw(\.|\[|$)')


def _name(node):
    """A call's function as a dotted name ('exp.gid'), or its source where it is not one."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return '%s.%s' % (_name(node.value), node.attr)
    return ast.unparse(node)


_NOT_LITERAL = object()


def _literal(node):
    """The literal value of ``node``, or _NOT_LITERAL; a literal Python cannot evaluate fails the test."""
    try:
        return ast.literal_eval(node)
    except ValueError:
        return _NOT_LITERAL
    except TypeError as e:
        raise AssertionError('a literal of the recipe cannot be evaluated (%s): %s' % (e, ast.unparse(node)))


def _value(node):
    v = _literal(node)
    if v is not _NOT_LITERAL:
        return v
    if isinstance(node, ast.Call):
        return '<call %s>' % _name(node.func)
    return '<%s>' % ast.unparse(node)


def _tree(script):
    try:
        return ast.parse(script)
    except SyntaxError as e:
        raise AssertionError('the recipe is not Python (%s): %r' % (e, script))


def calls(script):
    """{dotted name: (positional arguments, keyword arguments)} of every call in ``script``, values as Python
    values (tuples stay tuples, dict keys keep their type)."""
    out = {}
    for node in ast.walk(_tree(script)):
        if isinstance(node, ast.Call):
            name = _name(node.func)
            key, n = name, 1
            while key in out:
                n += 1
                key = '%s#%d' % (name, n)
            assert all(k.arg is not None for k in node.keywords), (name, script)      # no **kwargs in a recipe
            out[key] = ([_value(a) for a in node.args], {k.arg: _value(k.value) for k in node.keywords})
    return out


def _expr(node):
    """An expression's skeleton: a call as its name and positional arguments, a literal as its value, anything else
    as its source."""
    if isinstance(node, ast.Call):
        return dict(call=_name(node.func), nargs=len(node.args), args=[_expr(a) for a in node.args])
    v = _literal(node)
    if v is not _NOT_LITERAL:
        return dict(literal=plain(v))
    return dict(source=ast.unparse(node))


def _statements(body):
    out = []
    for st in body:
        if isinstance(st, ast.ImportFrom):
            out.append(dict(kind='from', module=st.module, level=st.level,
                            names=[a.name if a.asname is None else '%s as %s' % (a.name, a.asname)
                                   for a in st.names]))
        elif isinstance(st, ast.Import):
            out.append(dict(kind='import', names=[a.name if a.asname is None else '%s as %s' % (a.name, a.asname)
                                                  for a in st.names]))
        elif isinstance(st, ast.Assign):
            out.append(dict(kind='assign', targets=[ast.unparse(t) for t in st.targets], value=_expr(st.value)))
        elif isinstance(st, ast.Expr):
            out.append(dict(kind='expr', value=_expr(st.value)))
        elif isinstance(st, (ast.If, ast.While)):
            out.append(dict(kind=type(st).__name__.lower(), head=ast.unparse(st.test), body=_statements(st.body),
                            orelse=_statements(st.orelse)))
        elif isinstance(st, ast.For):
            out.append(dict(kind='for', head='%s in %s' % (ast.unparse(st.target), ast.unparse(st.iter)),
                            body=_statements(st.body), orelse=_statements(st.orelse)))
        elif isinstance(st, ast.With):
            out.append(dict(kind='with', head=', '.join(ast.unparse(i) for i in st.items),
                            body=_statements(st.body)))
        elif isinstance(st, ast.Try):
            out.append(dict(kind='try', body=_statements(st.body),
                            handlers=[dict(head=ast.unparse(h.type) if h.type is not None else '',
                                           body=_statements(h.body)) for h in st.handlers],
                            orelse=_statements(st.orelse), final=_statements(st.finalbody)))
        else:                       # any other statement: by its kind and its source
            out.append(dict(kind=type(st).__name__.lower(), source=ast.unparse(st)))
    return out


def skeleton(script):
    """The statements of ``script`` in order, without their calls' keyword arguments (the module docstring)."""
    return _statements(_tree(script).body)


def plain(v):
    """JSON-ready: tuples as lists, dict keys as text."""
    if isinstance(v, dict):
        return {str(k): plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [plain(x) for x in v]
    return v


def parse(script):
    """``skeleton(script)`` and ``calls(script)`` as the goldens store them: {'statements': [...], 'calls':
    {name + '()': {'args': [...], 'kw': {...}}}}."""
    return dict(statements=skeleton(script),
                calls={name + '()': dict(args=plain(args), kw=plain(kw)) for name, (args, kw) in calls(script).items()})


def held(where):
    """True where a dict at path ``where`` is compared on the keys the golden holds (inside a call's keyword
    arguments, below a segment '().kw'); False where its key set is exact."""
    return bool(_HELD.search(where))
