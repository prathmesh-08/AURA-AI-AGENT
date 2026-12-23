
def calculator(expression: str) -> str:
    """
    Safely evaluate basic mathematical expressions.
    Supports addition, subtraction, multiplication,
    division, and parentheses.
    """

    import ast
    import operator

    allowed_operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.USub: operator.neg,
        ast.UAdd: operator.pos,
    }

    def evaluate(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value

        if isinstance(node, ast.BinOp) and type(node.op) in allowed_operators:
            left = evaluate(node.left)
            right = evaluate(node.right)

            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("Exponent is too large.")

            result = allowed_operators[type(node.op)](left, right)

            if abs(result) > 1e100:
                raise ValueError("Result is too large.")

            return result

        if isinstance(node, ast.UnaryOp) and type(node.op) in allowed_operators:
            return allowed_operators[type(node.op)](evaluate(node.operand))

        raise ValueError("Unsupported mathematical expression.")

    try:
        if not expression.strip() or len(expression) > 200:
            return "Error: Invalid expression."

        tree = ast.parse(expression, mode="eval")
        result = evaluate(tree.body)

        return str(result)

    except ZeroDivisionError:
        return "Error: Division by zero is not allowed."

    except (ValueError, SyntaxError, OverflowError, TypeError):
        return "Error: Invalid or unsupported mathematical expression."
