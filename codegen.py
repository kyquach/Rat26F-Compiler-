"""Shared pieces for Assignment 3: the symbol table and the instruction table.

Everyone imports from here, so agree on these method names before you split up.
"""


class SemanticError(Exception):
    pass


class SymbolTable:
    def __init__(self):
        self.memory_address = 10000
        self.table = {}  # lexeme -> (address, type)

    def lookup(self, lexeme):
        """Return the address of lexeme, or None if it isn't declared."""
        entry = self.table.get(lexeme)
        return entry[0] if entry else None

    def insert(self, lexeme, id_type, line):
        if lexeme in self.table:
            raise SemanticError(f"Semantic error on line {line}: '{lexeme}' is already declared")
        self.table[lexeme] = (self.memory_address, id_type)
        self.memory_address += 1

    def get_address(self, lexeme, line):
        """Like lookup, but raises the undeclared identifier error for you."""
        if lexeme not in self.table:
            raise SemanticError(f"Semantic error on line {line}: '{lexeme}' is used but not declared")
        return self.table[lexeme][0]

    def get_type(self, lexeme, line):
        self.get_address(lexeme, line)
        return self.table[lexeme][1]

    def print_table(self, out):
        out.write("\nSymbol Table\n")
        out.write(f"{'Identifier':<15}{'MemoryLocation':<18}{'Type'}\n")
        for lexeme, (address, id_type) in self.table.items():
            out.write(f"{lexeme:<15}{address:<18}{id_type}\n")


class InstructionTable:
    MAX_SIZE = 1000

    def __init__(self):
        self.instructions = []  # instruction i lives at index i - 1
        self.jump_stack = []

    def next_address(self):
        """Address the next generated instruction will get (starts at 1)."""
        return len(self.instructions) + 1

    def gen_instr(self, op, operand=None):
        if len(self.instructions) >= self.MAX_SIZE:
            raise SemanticError("Instruction table is full")
        self.instructions.append([op, operand])

    def push_jump(self, address):
        """Remember the address of a JUMPZ/JUMP whose target isn't known yet."""
        self.jump_stack.append(address)

    def back_patch(self, target):
        """Fill in the most recent unfinished jump so it goes to target."""
        address = self.jump_stack.pop()
        self.instructions[address - 1][1] = target

    def print_listing(self, out):
        out.write("\nAssembly Code Listing\n")
        for i, (op, operand) in enumerate(self.instructions, start=1):
            out.write(f"{i:<5}{op:<8}{'' if operand is None else operand}\n")
