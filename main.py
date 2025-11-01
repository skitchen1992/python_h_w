from typing import List, Optional
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel


app = FastAPI(title="Calculator API")


# ============ Состояние приложения ============
current_expression: str = ""


# ============ Модели запросов/ответов ============
class BinaryRequest(BaseModel):
    a: float
    b: float


class ExpressionRequest(BaseModel):
    expression: str


class AppendBinaryRequest(BaseModel):
    op: str
    a: float
    b: float


# ============ Утилиты парсера выражений ============
def tokenize(expression: str) -> List[str]:
    tokens: List[str] = []
    i = 0
    n = len(expression)
    prev_token: Optional[str] = None

    def is_operator(tok: Optional[str]) -> bool:
        return tok in {"+", "-", "*", "/", "u-"}

    while i < n:
        ch = expression[i]
        if ch.isspace():
            i += 1
            continue

        if ch.isdigit() or ch == ".":
            start = i
            i += 1
            while i < n and (expression[i].isdigit() or expression[i] == "."):
                i += 1
            tokens.append(expression[start:i])
            prev_token = tokens[-1]
            continue

        if ch in "+-*/()":
            # Обработка унарного минуса
            if ch == "-":
                if prev_token is None or prev_token in {"(", "+", "-", "*", "/", "u-"}:
                    tokens.append("u-")
                    prev_token = "u-"
                    i += 1
                    continue
            tokens.append(ch)
            prev_token = ch
            i += 1
            continue

        raise HTTPException(status_code=400, detail=f"Недопустимый символ: '{ch}'")

    return tokens


def to_rpn(tokens: List[str]) -> List[str]:
    output: List[str] = []
    stack: List[str] = []

    precedence = {"+": 1, "-": 1, "*": 2, "/": 2, "u-": 3}
    right_assoc = {"u-"}

    for tok in tokens:
        if tok.replace(".", "", 1).isdigit():
            output.append(tok)
        elif tok in precedence:
            while stack and stack[-1] in precedence and (
                precedence[stack[-1]] > precedence[tok]
                or (precedence[stack[-1]] == precedence[tok] and tok not in right_assoc)
            ):
                output.append(stack.pop())
            stack.append(tok)
        elif tok == "(":
            stack.append(tok)
        elif tok == ")":
            while stack and stack[-1] != "(":
                output.append(stack.pop())
            if not stack:
                raise HTTPException(status_code=400, detail="Несбалансированные скобки")
            stack.pop()  # remove '('
        else:
            raise HTTPException(status_code=400, detail=f"Неизвестный токен: {tok}")

    while stack:
        top = stack.pop()
        if top in {"(", ")"}:
            raise HTTPException(status_code=400, detail="Несбалансированные скобки")
        output.append(top)

    return output


def eval_rpn(rpn: List[str]) -> float:
    stack: List[float] = []
    for tok in rpn:
        if tok.replace(".", "", 1).isdigit():
            stack.append(float(tok))
            continue
        if tok == "u-":
            if not stack:
                raise HTTPException(status_code=400, detail="Неверное унарное выражение")
            a = stack.pop()
            stack.append(-a)
            continue
        if tok in {"+", "-", "*", "/"}:
            if len(stack) < 2:
                raise HTTPException(status_code=400, detail="Неверное выражение")
            b = stack.pop()
            a = stack.pop()
            if tok == "+":
                stack.append(a + b)
            elif tok == "-":
                stack.append(a - b)
            elif tok == "*":
                stack.append(a * b)
            elif tok == "/":
                if b == 0:
                    raise HTTPException(status_code=400, detail="Деление на ноль")
                stack.append(a / b)
            continue
        raise HTTPException(status_code=400, detail=f"Неизвестная операция: {tok}")

    if len(stack) != 1:
        raise HTTPException(status_code=400, detail="Неверное выражение")
    return stack[0]


def evaluate_expression(expr: str) -> float:
    tokens = tokenize(expr)
    rpn = to_rpn(tokens)
    return eval_rpn(rpn)


# ============ Базовые операции ============
@app.get("/calc/add")
def add(a: float = Query(...), b: float = Query(...)):
    return {"result": a + b}


@app.get("/calc/sub")
def sub(a: float = Query(...), b: float = Query(...)):
    return {"result": a - b}


@app.get("/calc/mul")
def mul(a: float = Query(...), b: float = Query(...)):
    return {"result": a * b}


@app.get("/calc/div")
def div(a: float = Query(...), b: float = Query(...)):
    if b == 0:
        raise HTTPException(status_code=400, detail="Деление на ноль")
    return {"result": a / b}


# ============ Работа с выражениями (состояние) ============
@app.get("/expression/view")
def view_expression():
    return {"expression": current_expression}


@app.post("/expression/set")
def set_expression(req: ExpressionRequest):
    global current_expression
    current_expression = req.expression.strip()
    return {"expression": current_expression}


@app.post("/expression/clear")
def clear_expression():
    global current_expression
    current_expression = ""
    return {"expression": current_expression}


@app.get("/expression/execute")
def execute_expression():
    if not current_expression:
        raise HTTPException(status_code=400, detail="Текущее выражение пусто")
    result = evaluate_expression(current_expression)
    return {"expression": current_expression, "result": result}


# Дополнительно: прямое вычисление выражения без сохранения состояния
@app.post("/expression/evaluate")
def evaluate(req: ExpressionRequest):
    expr = req.expression.strip()
    if not expr:
        raise HTTPException(status_code=400, detail="Пустое выражение")
    result = evaluate_expression(expr)
    return {"expression": expr, "result": result}


@app.get("/")
def root():
    return {"service": "Calculator API", "endpoints": [
        "/calc/add?a=1&b=2",
        "/calc/sub?a=5&b=3",
        "/calc/mul?a=2&b=4",
        "/calc/div?a=10&b=2",
        "/expression/view",
        "/expression/set",
        "/expression/clear",
        "/expression/execute",
        "/expression/evaluate"
    ]}