"""A recipe's text as values, for goldens that hold numbers within a tolerance, not incidental structure (#819, as
#796 did for the Fit lines window's goldens; the owner, 2026-12-18: "Goldens hold numbers within a tolerance, not
incidental structure").

``calls(script)`` parses a recipe with ``ast``: each call by its dotted name ('exp.gid', 'GIDParams', 'gid.save'), as
its positional arguments and its keyword arguments, literal values as Python values; an argument that is no literal
is written as a marker string: '<call GIDParams>' for a call (so that the call it names must be there too), the
argument's source otherwise. ``parse(script)`` is the same made JSON-ready, as the goldens store it: tuples as lists,
dict keys as text (a dict keyed by numbers, such as exp.gid's ``points``, is checked with its real keys by the test
that is about it). A name called twice is written 'name#2' the second time, so that no call is lost.

``held(where)`` says whether a dict at path ``where`` (as the goldens' comparisons name it) lies inside a call's
keyword arguments: such a dict (the keyword arguments themselves, GIDParams' and FitOptions' fields, monitor_doubt,
errors) is compared on the keys the golden holds, so that a new keyword or field passes and a lost one fails. Every
other dict, the calls and each call's two parts among them, keeps its exact key set."""
import ast
import re

_HELD = re.compile(r'\.kw(\.|\[|$)')


def _name(node):
    """A call's function as a dotted name ('exp.gid'), or its source where it is not one."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return '%s.%s' % (_name(node.value), node.attr)
    return ast.unparse(node)


def _value(node):
    try:
        return ast.literal_eval(node)
    except ValueError:
        if isinstance(node, ast.Call):
            return '<call %s>' % _name(node.func)
        return '<%s>' % ast.unparse(node)


def calls(script):
    """{dotted name: (positional arguments, keyword arguments)} of every call in ``script``, values as Python
    values (tuples stay tuples, dict keys keep their type)."""
    out = {}
    for node in ast.walk(ast.parse(script)):
        if isinstance(node, ast.Call):
            name = _name(node.func)
            key, n = name, 1
            while key in out:
                n += 1
                key = '%s#%d' % (name, n)
            assert all(k.arg is not None for k in node.keywords), (name, script)      # no **kwargs in a recipe
            out[key] = ([_value(a) for a in node.args], {k.arg: _value(k.value) for k in node.keywords})
    return out


def plain(v):
    """JSON-ready: tuples as lists, dict keys as text."""
    if isinstance(v, dict):
        return {str(k): plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [plain(x) for x in v]
    return v


def parse(script):
    """``calls(script)`` as the goldens store it: {name: {'args': [...], 'kw': {...}}}."""
    return {name: dict(args=plain(args), kw=plain(kw)) for name, (args, kw) in calls(script).items()}


def held(where):
    """True where a dict at path ``where`` is compared on the keys the golden holds (inside a call's keyword
    arguments); False where its key set is exact."""
    return bool(_HELD.search(where))
