"""Bounded expression evaluator. No eval/exec, imports, attributes or calls."""
import ast, json, operator, math
OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.Mod:operator.mod,ast.FloorDiv:operator.floordiv}
class ExpressionError(ValueError): pass

def solve(source, inputs):
    if len(source)>2000: raise ExpressionError("Expression too long")
    try: tree=ast.parse(source,mode="eval")
    except (SyntaxError,ValueError) as e: raise ExpressionError("Invalid expression") from e
    if sum(1 for _ in ast.walk(tree))>150: raise ExpressionError("Expression too complex")
    def bounded(v):
        if type(v) is int and v.bit_length()>128: raise ExpressionError("Integer exceeds limit")
        if type(v) is float and (not math.isfinite(v) or abs(v)>1e30): raise ExpressionError("Number exceeds limit")
        if isinstance(v,str) and len(v)>4096: raise ExpressionError("String exceeds limit")
        return v
    def visit(n,depth=0):
        if depth>20: raise ExpressionError("Nesting limit")
        def child(x): return visit(x,depth+1)
        if isinstance(n,ast.Constant) and type(n.value) in (str,int,float,bool,type(None)): return bounded(n.value)
        if isinstance(n,ast.Name) and n.id in inputs:
            v=inputs[n.id]
            if type(v) not in (int,float,str,bool,type(None)): raise ExpressionError("Only scalar inputs supported")
            return bounded(v)
        if isinstance(n,ast.BinOp) and type(n.op) in OPS:
            a,b=child(n.left),child(n.right)
            if type(a) not in (int,float) or type(b) not in (int,float): raise ExpressionError("Arithmetic requires numbers")
            try: return bounded(OPS[type(n.op)](a,b))
            except ArithmeticError as e: raise ExpressionError("Arithmetic error") from e
        if isinstance(n,ast.UnaryOp) and type(n.op) in (ast.USub,ast.UAdd):
            v=child(n.operand)
            if type(v) not in (int,float): raise ExpressionError("Expected number")
            return bounded(-v if isinstance(n.op,ast.USub) else v)
        if isinstance(n,ast.Compare) and len(n.ops)==1:
            a,b=child(n.left),child(n.comparators[0])
            op={ast.Eq:operator.eq,ast.NotEq:operator.ne,ast.Lt:operator.lt,ast.LtE:operator.le,ast.Gt:operator.gt,ast.GtE:operator.ge}.get(type(n.ops[0]))
            if op:
                try: return op(a,b)
                except TypeError as e: raise ExpressionError("Incompatible comparison") from e
        if isinstance(n,ast.IfExp): return child(n.body if child(n.test) else n.orelse)
        raise ExpressionError("Unsupported expression syntax")
    return visit(tree.body)
