# tests/rhosocial/activerecord_test/feature/backend/sqlite/dialect/expressions/test_expr_operators.py
from rhosocial.activerecord.backend.expression import Column, FunctionCall, Parameter
from rhosocial.activerecord.backend.expression.functions import current_timestamp
from rhosocial.activerecord.backend.expression.operators.operators import (
    ArithmeticOperation,
    BinaryExpression,
    SQLOperation,
    UnaryExpression,
)
from rhosocial.activerecord.backend.impl.sqlite.dialect import SQLiteDialect


class TestSQLOperation:
    """Tests for SQLOperation representing generic SQL operations."""

    def test_sql_operation_with_operands(self, sqlite_dialect_3_8_0: SQLiteDialect):
        """Test SQLOperation with multiple operands."""
        operand1 = Parameter(sqlite_dialect_3_8_0, "value1")
        operand2 = Column(sqlite_dialect_3_8_0, "column_name")

        sql_op = SQLOperation(sqlite_dialect_3_8_0, "CUSTOM_OP", operand1, operand2)

        sql, params = sql_op.to_sql()

        assert "CUSTOM_OP(" in sql
        assert params == ("value1",)

    def test_sql_operation_basic(self, sqlite_dialect_3_8_0: SQLiteDialect):
        """Test basic SQLOperation functionality."""
        operand1 = Parameter(sqlite_dialect_3_8_0, "value")
        sql_op = SQLOperation(sqlite_dialect_3_8_0, "UPPER", operand1)
        sql, params = sql_op.to_sql()
        assert sql == "UPPER(?)"
        assert params == ("value",)


class TestBinaryExpression:
    """Tests for BinaryExpression representing binary operations."""

    def test_binary_expression_concatenation(self, sqlite_dialect_3_8_0: SQLiteDialect):
        """Test binary expression with concatenation operator."""
        left = Column(sqlite_dialect_3_8_0, "first_name")
        right = Column(sqlite_dialect_3_8_0, "last_name")
        binary_expr = BinaryExpression(sqlite_dialect_3_8_0, "||", left, right)

        sql, params = binary_expr.to_sql()
        assert sql == '"first_name" || "last_name"'
        assert params == ()

    def test_binary_expression_with_literal(self, sqlite_dialect_3_8_0: SQLiteDialect):
        """Test binary expression with a literal operand."""
        left = Column(sqlite_dialect_3_8_0, "price")
        right = Parameter(sqlite_dialect_3_8_0, 100)
        binary_expr = BinaryExpression(sqlite_dialect_3_8_0, ">", left, right)

        sql, params = binary_expr.to_sql()
        assert sql == '"price" > ?'
        assert params == (100,)


class TestUnaryExpression:
    """Tests for UnaryExpression representing unary operations."""

    def test_unary_not_expression(self, sqlite_dialect_3_8_0: SQLiteDialect):
        """Test unary NOT expression."""
        operand = Column(sqlite_dialect_3_8_0, "active")
        unary_expr = UnaryExpression(sqlite_dialect_3_8_0, "NOT", operand)

        sql, params = unary_expr.to_sql()
        assert sql == 'NOT "active"'
        assert params == ()

    def test_unary_negation_expression(self, sqlite_dialect_3_8_0: SQLiteDialect):
        """Test unary negation expression."""
        operand = Column(sqlite_dialect_3_8_0, "balance")
        unary_expr = UnaryExpression(sqlite_dialect_3_8_0, "-", operand, pos="before")

        sql, params = unary_expr.to_sql()
        assert sql == '- "balance"'
        assert params == ()


class TestArithmeticOperation:
    """Tests for ArithmeticOperation representing arithmetic operations."""

    def test_addition_arithmetic_expression(self, sqlite_dialect_3_8_0: SQLiteDialect):
        """Test addition arithmetic expression."""
        left = Column(sqlite_dialect_3_8_0, "price")
        right = Parameter(sqlite_dialect_3_8_0, 10)
        arithmetic_expr = ArithmeticOperation(sqlite_dialect_3_8_0, "add", left, right)

        sql, params = arithmetic_expr.to_sql()
        assert sql == '"price" + ?'
        assert params == (10,)

    def test_subtraction_arithmetic_expression(self, sqlite_dialect_3_8_0: SQLiteDialect):
        """Test subtraction arithmetic expression."""
        left = Column(sqlite_dialect_3_8_0, "balance")
        right = Parameter(sqlite_dialect_3_8_0, 50)
        arithmetic_expr = ArithmeticOperation(sqlite_dialect_3_8_0, "sub", left, right)

        sql, params = arithmetic_expr.to_sql()
        assert sql == '"balance" - ?'
        assert params == (50,)

    def test_multiplication_arithmetic_expression(self, sqlite_dialect_3_8_0: SQLiteDialect):
        """Test multiplication arithmetic expression."""
        left = Column(sqlite_dialect_3_8_0, "quantity")
        right = Column(sqlite_dialect_3_8_0, "unit_price")
        arithmetic_expr = ArithmeticOperation(sqlite_dialect_3_8_0, "mul", left, right)

        sql, params = arithmetic_expr.to_sql()
        assert sql == '"quantity" * "unit_price"'
        assert params == ()

    def test_division_arithmetic_expression(self, sqlite_dialect_3_8_0: SQLiteDialect):
        """Test division arithmetic expression."""
        left = Column(sqlite_dialect_3_8_0, "total")
        right = Parameter(sqlite_dialect_3_8_0, 12)
        arithmetic_expr = ArithmeticOperation(sqlite_dialect_3_8_0, "div", left, right)

        sql, params = arithmetic_expr.to_sql()
        assert sql == '"total" / ?'
        assert params == (12,)

    def test_modulo_arithmetic_expression(self, sqlite_dialect_3_8_0: SQLiteDialect):
        """Test modulo arithmetic expression."""
        left = Column(sqlite_dialect_3_8_0, "value")
        right = Parameter(sqlite_dialect_3_8_0, 10)
        arithmetic_expr = ArithmeticOperation(sqlite_dialect_3_8_0, "mod", left, right)

        sql, params = arithmetic_expr.to_sql()
        assert sql == '"value" % ?'
        assert params == (10,)


class TestTypedValueFunctions:
    """Tests for typed nodes that replace raw timestamp text."""

    def test_current_timestamp_function(self, sqlite_dialect_3_8_0: SQLiteDialect):
        """The typed niladic function renders CURRENT_TIMESTAMP."""
        expr = current_timestamp(sqlite_dialect_3_8_0)
        sql, params = expr.to_sql()
        assert sql == "CURRENT_TIMESTAMP"
        assert params == ()

    def test_datetime_function_with_inline_values(self, sqlite_dialect_3_8_0: SQLiteDialect):
        """A typed function call renders its inlined values without binding them."""
        expr = FunctionCall(
            sqlite_dialect_3_8_0,
            "datetime",
            Parameter(sqlite_dialect_3_8_0, "now", inline=True),
            Parameter(sqlite_dialect_3_8_0, "localtime", inline=True),
        )
        sql, params = expr.to_sql()
        assert sql == "DATETIME('now', 'localtime')"
        assert params == ()
