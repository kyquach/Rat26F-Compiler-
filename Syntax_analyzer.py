from codegen import SymbolTable, InstructionTable, SemanticError

# Simplified Rat26F: no "real" type and no function definitions
QUALIFIERS = {"integer", "boolean"}
RELOP_CODES = {"==": "EQU", "!=": "NEQ", ">": "GRT", "<": "LES", "<=": "LEQ", ">=": "GEQ"}
ARITH_CODES = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV"}


class ParserError(Exception):
    pass


class SyntaxAnalyzer:
    def __init__(self, lexer, output_file, print_rules=True):
        self.lexer = lexer
        self.output_file = output_file
        self.print_rules = print_rules
        self.current_token = None

        # Assignment 3: every declared identifier goes in the symbol table,
        # and the generated assembly goes in the instruction table
        self.symtab = SymbolTable()
        self.code = InstructionTable()

    # Helpers shared by every part of the parser

    def next_token(self):
        self.current_token = self.lexer.lexer()
        # The token trace is only written together with the rules (print_rules=True)
        if self.current_token is not None and self.print_rules:
            token, lexeme = self.current_token.token, self.current_token.lexeme
            self.output_file.write(f"Token: {token:<20} Lexeme: {lexeme}\n")

    def print_rule(self, rule):
        if self.print_rules:
            self.output_file.write(f"     {rule}\n")

    def check(self, lexeme):
        return self.current_token is not None and self.current_token.lexeme.lower() == lexeme

    def check_type(self, token_type):
        return self.current_token is not None and self.current_token.token == token_type

    def is_qualifier(self):
        return self.check_type("keyword") and self.current_token.lexeme.lower() in QUALIFIERS

    def line(self):
        if self.current_token is None:
            return self.lexer.line_number
        return self.current_token.line

    def match(self, lexeme):
        if not self.check(lexeme):
            self.error(f"'{lexeme}'")
        self.next_token()

    def match_type(self, token_type):
        if not self.check_type(token_type):
            self.error(token_type)
        self.next_token()

    def error(self, expected):
        if self.current_token is None:
            raise ParserError(f"Syntax error on line {self.lexer.line_number}: "
                              f"expected {expected}, but reached the end of the file")
        token = self.current_token
        raise ParserError(f"Syntax error on line {token.line}: expected {expected}, "
                          f"but found {token.token} '{token.lexeme}'")

    def parse(self):
        self.next_token()
        try:
            self.parse_rat26f()
        except (ParserError, SemanticError) as message:
            self.output_file.write(f"\n{message}\n")
            print(message)
            return False
        # Final listing: the assembly code, then the symbol table
        self.code.print_listing(self.output_file)
        self.symtab.print_table(self.output_file)
        return True

    # Part 1: program structure and declarations

    def parse_rat26f(self):
        self.print_rule("<Rat26F> -> @ <Opt Declaration List> @ <Statement List>")
        if self.check("function"):
            raise SemanticError(f"Semantic error on line {self.line()}: function definitions "
                                f"are not allowed in simplified Rat26F")
        self.match("@")
        self.parse_opt_declaration_list()
        self.match("@")
        self.parse_statement_list()
        if self.current_token is not None:
            self.error("end of file")

    def parse_qualifier(self):
        """Return the type name ("integer" or "boolean")."""
        if self.check("real"):
            raise SemanticError(f"Semantic error on line {self.line()}: the real type "
                                f"is not allowed in simplified Rat26F")
        if not self.is_qualifier():
            self.error("integer or boolean")
        qualifier = self.current_token.lexeme.lower()
        self.print_rule(f"<Qualifier> -> {qualifier}")
        self.next_token()
        return qualifier

    def parse_opt_declaration_list(self):
        if self.is_qualifier() or self.check("real"):
            self.print_rule("<Opt Declaration List> -> <Declaration List>")
            self.parse_declaration_list()
        else:
            self.print_rule("<Opt Declaration List> -> <Empty>")
            self.parse_empty()

    def parse_declaration_list(self):
        self.print_rule("<Declaration List> -> <Declaration> ; <Declaration List Prime>")
        self.parse_declaration()
        self.match(";")
        self.parse_declaration_list_prime()

    def parse_declaration_list_prime(self):
        if self.is_qualifier() or self.check("real"):
            self.print_rule("<Declaration List Prime> -> <Declaration List>")
            self.parse_declaration_list()
        else:
            self.print_rule("<Declaration List Prime> -> ε")

    def parse_declaration(self):
        self.print_rule("<Declaration> -> <Qualifier> <IDs>")
        id_type = self.parse_qualifier()
        self.parse_ids(id_type)

    def parse_ids(self, id_type=None):
        """With a type, declare each identifier. Without one (inside get),
        each identifier must already be declared; it is read with STDIN, POPM."""
        self.print_rule("<IDs> -> <Identifier> <IDs Prime>")
        line = self.line()
        if not self.check_type("identifier"):
            self.error("identifier")
        lexeme = self.current_token.lexeme
        self.next_token()
        if id_type is None:
            address, _ = self.use_identifier(lexeme, line)
            self.code.gen_instr("STDIN")
            self.code.gen_instr("POPM", address)
        else:
            self.symtab.insert(lexeme, id_type, line)
        self.parse_ids_prime(id_type)

    def parse_ids_prime(self, id_type=None):
        if self.check(","):
            self.print_rule("<IDs Prime> -> , <IDs>")
            self.match(",")
            self.parse_ids(id_type)
        else:
            self.print_rule("<IDs Prime> -> ε")

    def parse_empty(self):
        self.print_rule("<Empty> -> ε")

    # Symbol table and type checking helpers

    def use_identifier(self, lexeme, line):
        """Return (address, type) of a declared identifier, or raise the
        undeclared identifier error."""
        address = self.symtab.get_address(lexeme, line)
        return address, self.symtab.get_type(lexeme, line)

    def check_types_match(self, left, right, line):
        if left != right:
            raise SemanticError(f"Semantic error on line {line}: type mismatch "
                                f"({left} and {right})")

    def check_arithmetic(self, operand_type, op, line):
        if operand_type != "integer":
            raise SemanticError(f"Semantic error on line {line}: arithmetic operator '{op}' "
                                f"cannot be used on {operand_type} values")

    # Part 2 and 3: statements

    def is_statement_start(self):
        if self.check_type("identifier") or self.check("{"):
            return True
        return any(self.check(k) for k in ("if", "return", "put", "get", "while"))

    def parse_statement_list(self):
        self.print_rule("<Statement List> -> <Statement> <Statement List Prime>")
        self.parse_statement()
        self.parse_statement_list_prime()

    def parse_statement_list_prime(self):
        if self.is_statement_start():
            self.print_rule("<Statement List Prime> -> <Statement List>")
            self.parse_statement_list()
        else:
            self.print_rule("<Statement List Prime> -> ε")

    def parse_statement(self):
        if self.check("{"):
            self.print_rule("<Statement> -> <Compound>")
            self.parse_compound()
        elif self.check_type("identifier"):
            self.print_rule("<Statement> -> <Assign>")
            self.parse_assign()
        elif self.check("if"):
            self.print_rule("<Statement> -> <If>")
            self.parse_if()
        elif self.check("return"):
            raise SemanticError(f"Semantic error on line {self.line()}: 'return' is not "
                                f"allowed because simplified Rat26F has no functions")
        elif self.check("put"):
            self.print_rule("<Statement> -> <Print>")
            self.parse_print()
        elif self.check("get"):
            self.print_rule("<Statement> -> <Scan>")
            self.parse_scan()
        elif self.check("while"):
            self.print_rule("<Statement> -> <While>")
            self.parse_while()
        else:
            self.error("a statement")

    def parse_compound(self):
        self.print_rule("<Compound> -> { <Statement List> }")
        self.match("{")
        self.parse_statement_list()
        self.match("}")

    def parse_assign(self):
        self.print_rule("<Assign> -> <Identifier> = <Expression> ;")
        line = self.line()
        if not self.check_type("identifier"):
            self.error("identifier")
        address, id_type = self.use_identifier(self.current_token.lexeme, line)
        self.next_token()
        self.match("=")
        expr_type = self.parse_expression()
        self.check_types_match(id_type, expr_type, line)
        self.match(";")
        self.code.gen_instr("POPM", address)

    def parse_if(self):
        self.print_rule("<If> -> if ( <Condition> ) <Statement> <If Prime>")
        self.match("if")
        self.match("(")
        self.parse_condition()
        self.match(")")
        self.parse_statement()
        self.parse_if_prime()

    def parse_if_prime(self):
        if self.check("fi"):
            self.print_rule("<If Prime> -> fi")
            self.match("fi")
            # With no else, I send a false condition to a LABEL right after the if
            self.code.back_patch(self.code.next_address())
            self.code.gen_instr("LABEL")
        elif self.check("else"):
            self.print_rule("<If Prime> -> else <Statement> fi")
            # I end the true branch with a JUMP over the else part
            jump_address = self.code.next_address()
            self.code.gen_instr("JUMP")
            # A false condition lands on a LABEL at the start of the else part
            self.code.back_patch(self.code.next_address())
            self.code.gen_instr("LABEL")
            self.code.push_jump(jump_address)
            self.match("else")
            self.parse_statement()
            self.match("fi")
            # The true branch's JUMP lands on a LABEL after the whole if
            self.code.back_patch(self.code.next_address())
            self.code.gen_instr("LABEL")
        else:
            self.error("'fi' or 'else'")

    def parse_print(self):
        self.print_rule("<Print> -> put ( <Expression> ) ;")
        self.match("put")
        self.match("(")
        self.parse_expression()
        self.match(")")
        self.match(";")
        self.code.gen_instr("STDOUT")

    def parse_scan(self):
        self.print_rule("<Scan> -> get ( <IDs> ) ;")
        self.match("get")
        self.match("(")
        self.parse_ids()
        self.match(")")
        self.match(";")

    def parse_while(self):
        self.print_rule("<While> -> while ( <Condition> ) <Statement>")
        # I mark the top of the loop so the body can jump back to the condition
        loop_address = self.code.next_address()
        self.code.gen_instr("LABEL")
        self.match("while")
        self.match("(")
        self.parse_condition()
        self.match(")")
        self.parse_statement()
        self.code.gen_instr("JUMP", loop_address)
        self.code.back_patch(self.code.next_address())

    def parse_condition(self):
        self.print_rule("<Condition> -> <Expression> <Relop> <Expression>")
        left = self.parse_expression()
        line = self.line()
        op = self.parse_relop()
        right = self.parse_expression()
        self.check_types_match(left, right, line)
        if left == "boolean" and op not in ("==", "!="):
            raise SemanticError(f"Semantic error on line {line}: operator '{op}' "
                                f"cannot be used on boolean values")
        # The comparison leaves 1 or 0 on the stack, and JUMPZ leaves the
        # if/while when it is 0. Its target gets back patched later.
        self.code.gen_instr(RELOP_CODES[op])
        self.code.push_jump(self.code.next_address())
        self.code.gen_instr("JUMPZ")

    def parse_relop(self):
        for op in RELOP_CODES:
            if self.check(op):
                self.print_rule(f"<Relop> -> {op}")
                self.next_token()
                return op
        self.error("a relational operator (==, !=, >, <, <=, >=)")

    # Expressions: each parse function returns the type of what it parsed

    def parse_expression(self):
        self.print_rule("<Expression> -> <Term> <Expression Prime>")
        return self.parse_expression_prime(self.parse_term())

    def parse_expression_prime(self, left):
        if self.check("+") or self.check("-"):
            op = self.current_token.lexeme
            line = self.line()
            self.print_rule(f"<Expression Prime> -> {op} <Term> <Expression Prime>")
            self.next_token()
            right = self.parse_term()
            self.check_types_match(left, right, line)
            self.check_arithmetic(left, op, line)
            self.code.gen_instr(ARITH_CODES[op])
            return self.parse_expression_prime(left)
        self.print_rule("<Expression Prime> -> ε")
        return left

    def parse_term(self):
        self.print_rule("<Term> -> <Factor> <Term Prime>")
        return self.parse_term_prime(self.parse_factor())

    def parse_term_prime(self, left):
        if self.check("*") or self.check("/"):
            op = self.current_token.lexeme
            line = self.line()
            self.print_rule(f"<Term Prime> -> {op} <Factor> <Term Prime>")
            self.next_token()
            right = self.parse_factor()
            self.check_types_match(left, right, line)
            self.check_arithmetic(left, op, line)
            self.code.gen_instr(ARITH_CODES[op])
            return self.parse_term_prime(left)
        self.print_rule("<Term Prime> -> ε")
        return left

    def parse_factor(self):
        if self.check("-"):
            line = self.line()
            self.print_rule("<Factor> -> - <Primary>")
            self.match("-")
            self.code.gen_instr("PUSHI", 0)          # -x is compiled as 0 - x
            operand_type = self.parse_primary()
            self.check_arithmetic(operand_type, "-", line)
            self.code.gen_instr("SUB")
            return operand_type
        self.print_rule("<Factor> -> <Primary>")
        return self.parse_primary()

    def parse_primary(self):
        token = self.current_token
        if self.check_type("identifier"):
            self.print_rule("<Primary> -> <Identifier>")
            address, id_type = self.use_identifier(token.lexeme, self.line())
            self.next_token()
            if self.check("("):
                raise SemanticError(f"Semantic error on line {self.line()}: function calls "
                                    f"are not allowed in simplified Rat26F")
            self.code.gen_instr("PUSHM", address)
            return id_type
        if self.check_type("integer"):
            self.print_rule("<Primary> -> <Integer>")
            self.next_token()
            self.code.gen_instr("PUSHI", int(token.lexeme))
            return "integer"
        if self.check_type("real"):
            raise SemanticError(f"Semantic error on line {self.line()}: the real type "
                                f"is not allowed in simplified Rat26F")
        if self.check("("):
            self.print_rule("<Primary> -> ( <Expression> )")
            self.match("(")
            expr_type = self.parse_expression()
            self.match(")")
            return expr_type
        if self.check("true") or self.check("false"):
            self.print_rule(f"<Primary> -> {token.lexeme.lower()}")
            self.next_token()
            self.code.gen_instr("PUSHI", 1 if token.lexeme.lower() == "true" else 0)
            return "boolean"
        self.error("identifier, integer, '(', 'true' or 'false'")
