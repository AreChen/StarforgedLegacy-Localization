"""Small cooked-Blueprint bytecode reader used for safe offset relocation.

UE serializes Blueprint expressions with package indices and FFieldPaths, while
the jump addresses stored in the loaded script refer to the deserialized
in-memory representation.  This module deliberately keeps only the structural
information needed by the localization patcher: raw expression boundaries,
in-memory sizes, localized text expression boundaries, and relocatable code
offset fields.

The reader covers the expression tokens observed in the game's cooked 0.3.x UI
Blueprints.  It fails closed on an unknown token so a new game build cannot be
silently emitted with guessed offsets.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import struct


# Core Kismet expression token values used by UE5.7 cooked Blueprint assets.
EX_LOCAL_VARIABLE = 0x00
EX_INSTANCE_VARIABLE = 0x01
EX_DEFAULT_VARIABLE = 0x02
EX_RETURN = 0x04
EX_JUMP = 0x06
EX_JUMP_IF_NOT = 0x07
EX_ASSERT = 0x09
EX_NOTHING = 0x0B
EX_NOTHING_INT32 = 0x0C
EX_LET = 0x0F
EX_BIT_FIELD_CONST = 0x11
EX_CLASS_CONTEXT = 0x12
EX_META_CAST = 0x13
EX_LET_BOOL = 0x14
EX_END_PARM_VALUE = 0x15
EX_END_FUNCTION_PARMS = 0x16
EX_SELF = 0x17
EX_SKIP = 0x18
EX_CONTEXT = 0x19
EX_CONTEXT_FAIL_SILENT = 0x1A
EX_VIRTUAL_FUNCTION = 0x1B
EX_FINAL_FUNCTION = 0x1C
EX_INT_CONST = 0x1D
EX_FLOAT_CONST = 0x1E
EX_STRING_CONST = 0x1F
EX_OBJECT_CONST = 0x20
EX_NAME_CONST = 0x21
EX_ROTATION_CONST = 0x22
EX_VECTOR_CONST = 0x23
EX_BYTE_CONST = 0x24
EX_INT_ZERO = 0x25
EX_INT_ONE = 0x26
EX_TRUE = 0x27
EX_FALSE = 0x28
EX_TEXT_CONST = 0x29
EX_NO_OBJECT = 0x2A
EX_TRANSFORM_CONST = 0x2B
EX_INT_CONST_BYTE = 0x2C
EX_NO_INTERFACE = 0x2D
EX_DYNAMIC_CAST = 0x2E
EX_STRUCT_CONST = 0x2F
EX_END_STRUCT_CONST = 0x30
EX_SET_ARRAY = 0x31
EX_END_ARRAY = 0x32
EX_PROPERTY_CONST = 0x33
EX_UNICODE_STRING_CONST = 0x34
EX_INT64_CONST = 0x35
EX_UINT64_CONST = 0x36
EX_DOUBLE_CONST = 0x37
EX_PRIMITIVE_CAST = 0x38
EX_SET_SET = 0x39
EX_END_SET = 0x3A
EX_SET_MAP = 0x3B
EX_END_MAP = 0x3C
EX_SET_CONST = 0x3D
EX_END_SET_CONST = 0x3E
EX_MAP_CONST = 0x3F
EX_END_MAP_CONST = 0x40
EX_VECTOR3F_CONST = 0x41
EX_STRUCT_MEMBER_CONTEXT = 0x42
EX_LET_MULTICAST_DELEGATE = 0x43
EX_LET_DELEGATE = 0x44
EX_LOCAL_VIRTUAL_FUNCTION = 0x45
EX_LOCAL_FINAL_FUNCTION = 0x46
EX_LOCAL_OUT_VARIABLE = 0x48
EX_INSTANCE_DELEGATE = 0x4B
EX_PUSH_EXECUTION_FLOW = 0x4C
EX_POP_EXECUTION_FLOW = 0x4D
EX_COMPUTED_JUMP = 0x4E
EX_POP_EXECUTION_FLOW_IF_NOT = 0x4F
EX_BREAKPOINT = 0x50
EX_INTERFACE_CONTEXT = 0x51
EX_OBJ_TO_INTERFACE_CAST = 0x52
EX_END_OF_SCRIPT = 0x53
EX_CROSS_INTERFACE_CAST = 0x54
EX_INTERFACE_TO_OBJ_CAST = 0x55
EX_WIRE_TRACEPOINT = 0x5A
EX_SKIP_OFFSET_CONST = 0x5B
EX_ADD_MULTICAST_DELEGATE = 0x5C
EX_CLEAR_MULTICAST_DELEGATE = 0x5D
EX_TRACEPOINT = 0x5E
EX_LET_OBJ = 0x5F
EX_LET_WEAK_OBJ_PTR = 0x60
EX_BIND_DELEGATE = 0x61
EX_REMOVE_MULTICAST_DELEGATE = 0x62
EX_CALL_MULTICAST_DELEGATE = 0x63
EX_LET_VALUE_ON_PERSISTENT_FRAME = 0x64
EX_ARRAY_CONST = 0x65
EX_END_ARRAY_CONST = 0x66
EX_SOFT_OBJECT_CONST = 0x67
EX_CALL_MATH = 0x68
EX_SWITCH_VALUE = 0x69
EX_INSTRUMENTATION_EVENT = 0x6A
EX_ARRAY_GET_BY_REF = 0x6B
EX_CLASS_SPARSE_DATA_VARIABLE = 0x6C
EX_FIELD_PATH_CONST = 0x6D


@dataclass(frozen=True)
class CodeOffsetField:
    """A serialized uint32 containing an in-memory code address."""

    raw_offset: int
    value: int
    token: int


@dataclass(frozen=True)
class TextConstRange:
    """Raw and loaded-memory extent of one EX_TextConst expression."""

    raw_start: int
    raw_end: int
    memory_start: int
    memory_end: int


@dataclass
class _Node:
    token: int
    raw_start: int
    raw_end: int
    memory_start: int
    memory_end: int
    code_fields: list[CodeOffsetField] = field(default_factory=list)
    textconsts: list[TextConstRange] = field(default_factory=list)
    numeric_field: CodeOffsetField | None = None


@dataclass(frozen=True)
class BlueprintBytecode:
    storage_size: int
    memory_size: int
    code_fields: tuple[CodeOffsetField, ...]
    textconsts: tuple[TextConstRange, ...]


class BytecodeParseError(ValueError):
    """Raised when a cooked Blueprint stream is not structurally recognized."""


class _Parser:
    def __init__(self, data: bytes) -> None:
        self.data = data
        self.pos = 0
        self.code_fields: list[CodeOffsetField] = []
        self.textconsts: list[TextConstRange] = []

    def _need(self, length: int) -> None:
        if length < 0 or self.pos + length > len(self.data):
            raise BytecodeParseError(
                f"truncated Blueprint bytecode at raw offset {self.pos}: need {length} bytes"
            )

    def _u8(self) -> int:
        self._need(1)
        value = self.data[self.pos]
        self.pos += 1
        return value

    def _u16(self) -> int:
        self._need(2)
        value = struct.unpack_from("<H", self.data, self.pos)[0]
        self.pos += 2
        return value

    def _u32(self) -> int:
        self._need(4)
        value = struct.unpack_from("<I", self.data, self.pos)[0]
        self.pos += 4
        return value

    def _i32(self) -> int:
        self._need(4)
        value = struct.unpack_from("<i", self.data, self.pos)[0]
        self.pos += 4
        return value

    def _skip(self, length: int) -> None:
        self._need(length)
        self.pos += length

    def _read_name(self) -> None:
        # FName: name-map index plus instance number in the serialized stream;
        # a loaded FName occupies 12 bytes in the in-memory script.
        self._skip(8)

    def _read_object_pointer(self) -> None:
        # FPackageIndex is four bytes on disk and an 8-byte loaded pointer.
        self._skip(4)

    def _read_property_pointer(self) -> None:
        # UE5.7 uses FFieldPathOwnerSerialization here.  It stores a count,
        # that many FNames, and an owner package index, while the loaded
        # KismetPropertyPointer has a fixed 8-byte representation.
        count = self._i32()
        if 0 <= count <= 128 and self.pos + count * 8 + 4 <= len(self.data):
            self._skip(count * 8 + 4)
            return
        raise BytecodeParseError(
            f"invalid UE5.7 FFieldPath property pointer at raw offset {self.pos - 4}: {count} entries"
        )

    def _read_utf8_string(self) -> int:
        end = self.data.find(b"\x00", self.pos)
        if end < 0:
            raise BytecodeParseError(f"unterminated UTF-8 Kismet string at raw offset {self.pos}")
        try:
            text = self.data[self.pos:end].decode("utf-8")
        except UnicodeDecodeError as exc:
            raise BytecodeParseError(f"invalid UTF-8 Kismet string at raw offset {self.pos}") from exc
        self.pos = end + 1
        return len(text) + 1

    def _read_unicode_string(self) -> int:
        start = self.pos
        while True:
            self._need(2)
            if self.data[self.pos : self.pos + 2] == b"\x00\x00":
                raw_length = self.pos - start + 2
                try:
                    text = self.data[start : self.pos].decode("utf-16-le")
                except UnicodeDecodeError as exc:
                    raise BytecodeParseError(
                        f"invalid UTF-16 Kismet string at raw offset {start}"
                    ) from exc
                self.pos += 2
                return 2 * (len(text) + 1)
            self.pos += 2

    def _field(self, raw_offset: int, token: int) -> CodeOffsetField:
        value = struct.unpack_from("<I", self.data, raw_offset)[0]
        return CodeOffsetField(raw_offset=raw_offset, value=value, token=token)

    @staticmethod
    def _combine(node: _Node, child: _Node) -> None:
        # Events are recorded on the parser as soon as their serialized field
        # or expression is encountered; nodes only retain local numeric fields
        # needed by EX_ComputedJump.
        return None

    def _record_code_field(self, node: _Node, field: CodeOffsetField) -> None:
        node.code_fields.append(field)
        self.code_fields.append(field)

    def _child(self, node: _Node, memory_cursor: int) -> tuple[_Node, int]:
        child = self._parse_expr(memory_cursor)
        self._combine(node, child)
        return child, child.memory_end

    def _end_node(self, token: int, raw_start: int, memory_start: int, memory_end: int) -> _Node:
        # The node is assembled incrementally because recursive children are
        # parsed before the final raw/memory end is known.  Callers pass the
        # already-populated temporary node through ``self._current`` only in
        # older revisions; keeping this helper simple is safer, so it is
        # replaced by the explicit finalization below.
        return _Node(token, raw_start, self.pos, memory_start, memory_end)

    def _parse_until(self, node: _Node, memory_cursor: int, end_token: int) -> int:
        while True:
            if self.pos >= len(self.data):
                raise BytecodeParseError(
                    f"missing array terminator 0x{end_token:02X} at raw offset {self.pos}"
                )
            if self.data[self.pos] == end_token:
                self.pos += 1
                return memory_cursor + 1
            _, memory_cursor = self._child(node, memory_cursor)

    def _parse_text(self, node: _Node, memory_cursor: int) -> int:
        literal_type = self._u8()
        memory_cursor += 1
        if literal_type == 0:  # Empty
            return memory_cursor
        if literal_type == 1:  # LocalizedText: source, key, namespace
            for _ in range(3):
                _, memory_cursor = self._child(node, memory_cursor)
            return memory_cursor
        if literal_type in (2, 3):  # InvariantText / LiteralString
            _, memory_cursor = self._child(node, memory_cursor)
            return memory_cursor
        if literal_type == 4:  # StringTableEntry
            self._read_object_pointer()
            memory_cursor += 8
            for _ in range(2):
                _, memory_cursor = self._child(node, memory_cursor)
            return memory_cursor
        raise BytecodeParseError(
            f"unsupported Blueprint text literal type {literal_type} at raw offset {node.raw_start}"
        )

    def _parse_expr(self, memory_start: int) -> _Node:
        raw_start = self.pos
        token = self._u8()
        memory_cursor = memory_start + 1
        node = _Node(token, raw_start, raw_start + 1, memory_start, memory_cursor)

        if token in {
            EX_NOTHING,
            EX_END_PARM_VALUE,
            EX_END_FUNCTION_PARMS,
            EX_SELF,
            EX_INT_ZERO,
            EX_INT_ONE,
            EX_TRUE,
            EX_FALSE,
            EX_NO_OBJECT,
            EX_NO_INTERFACE,
            EX_POP_EXECUTION_FLOW,
            EX_BREAKPOINT,
            EX_END_OF_SCRIPT,
            EX_WIRE_TRACEPOINT,
            EX_TRACEPOINT,
            EX_END_ARRAY,
            EX_END_STRUCT_CONST,
            EX_END_SET,
            EX_END_MAP,
            EX_END_SET_CONST,
            EX_END_MAP_CONST,
            EX_END_ARRAY_CONST,
        }:
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_NOTHING_INT32:
            self._skip(4)
            return self._end_node(token, raw_start, memory_start, memory_cursor + 4)

        if token in {
            EX_LOCAL_VARIABLE,
            EX_INSTANCE_VARIABLE,
            EX_DEFAULT_VARIABLE,
            EX_LOCAL_OUT_VARIABLE,
            EX_CLASS_SPARSE_DATA_VARIABLE,
        }:
            self._read_property_pointer()
            return self._end_node(token, raw_start, memory_start, memory_cursor + 8)

        if token == EX_RETURN:
            _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token in {EX_JUMP, EX_JUMP_IF_NOT, EX_SKIP}:
            field_offset = self.pos
            value = self._u32()
            field = CodeOffsetField(field_offset, value, token)
            self._record_code_field(node, field)
            memory_cursor += 4
            if token != EX_JUMP:
                _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_ASSERT:
            self._skip(3)  # line number (2) + debug flag (1)
            memory_cursor += 3
            _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_LET:
            self._read_property_pointer()
            memory_cursor += 8
            for _ in range(2):
                _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_BIT_FIELD_CONST:
            self._read_property_pointer()
            self._skip(1)
            return self._end_node(token, raw_start, memory_start, memory_cursor + 9)

        if token in {EX_CLASS_CONTEXT, EX_CONTEXT, EX_CONTEXT_FAIL_SILENT}:
            _, memory_cursor = self._child(node, memory_cursor)
            field_offset = self.pos
            value = self._u32()
            self._record_code_field(node, CodeOffsetField(field_offset, value, token))
            memory_cursor += 4
            self._read_property_pointer()
            memory_cursor += 8
            _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_META_CAST:
            self._read_object_pointer()
            memory_cursor += 8
            _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token in {EX_LET_BOOL, EX_LET_MULTICAST_DELEGATE, EX_LET_DELEGATE, EX_LET_OBJ, EX_LET_WEAK_OBJ_PTR}:
            for _ in range(2):
                _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_SKIP_OFFSET_CONST:
            field_offset = self.pos
            value = self._u32()
            self._record_code_field(node, CodeOffsetField(field_offset, value, token))
            return self._end_node(token, raw_start, memory_start, memory_cursor + 4)

        if token in {EX_VIRTUAL_FUNCTION, EX_LOCAL_VIRTUAL_FUNCTION}:
            self._read_name()
            memory_cursor += 12
            memory_cursor = self._parse_until(node, memory_cursor, EX_END_FUNCTION_PARMS)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token in {EX_FINAL_FUNCTION, EX_LOCAL_FINAL_FUNCTION, EX_CALL_MATH}:
            self._read_object_pointer()
            memory_cursor += 8
            memory_cursor = self._parse_until(node, memory_cursor, EX_END_FUNCTION_PARMS)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_INT_CONST:
            field_offset = self.pos
            self._skip(4)
            node.numeric_field = CodeOffsetField(field_offset, struct.unpack_from("<I", self.data, field_offset)[0], token)
            return self._end_node(token, raw_start, memory_start, memory_cursor + 4)

        if token == EX_INT_CONST_BYTE:
            field_offset = self.pos
            value = self._u8()
            node.numeric_field = CodeOffsetField(field_offset, value, token)
            return self._end_node(token, raw_start, memory_start, memory_cursor + 1)

        if token == EX_FLOAT_CONST:
            self._skip(4)
            return self._end_node(token, raw_start, memory_start, memory_cursor + 4)

        if token == EX_DOUBLE_CONST:
            self._skip(8)
            return self._end_node(token, raw_start, memory_start, memory_cursor + 8)

        if token in {EX_INT64_CONST, EX_UINT64_CONST}:
            self._skip(8)
            return self._end_node(token, raw_start, memory_start, memory_cursor + 8)

        if token == EX_STRING_CONST:
            memory_cursor += self._read_utf8_string()
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_UNICODE_STRING_CONST:
            memory_cursor += self._read_unicode_string()
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token in {EX_OBJECT_CONST, EX_DYNAMIC_CAST, EX_OBJ_TO_INTERFACE_CAST}:
            self._read_object_pointer()
            memory_cursor += 8
            if token != EX_OBJECT_CONST:
                _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_NAME_CONST:
            self._read_name()
            return self._end_node(token, raw_start, memory_start, memory_cursor + 12)

        if token in {EX_ROTATION_CONST, EX_VECTOR_CONST, EX_TRANSFORM_CONST, EX_VECTOR3F_CONST}:
            raise BytecodeParseError(
                f"constant token 0x{token:02X} needs an asset-specific numeric layout at raw offset {raw_start}"
            )

        if token == EX_BYTE_CONST:
            self._skip(1)
            return self._end_node(token, raw_start, memory_start, memory_cursor + 1)

        if token == EX_TEXT_CONST:
            memory_cursor = self._parse_text(node, memory_cursor)
            textconst = TextConstRange(raw_start, self.pos, memory_start, memory_cursor)
            node.textconsts.append(textconst)
            self.textconsts.append(textconst)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_STRUCT_CONST:
            self._read_object_pointer()
            self._skip(4)
            memory_cursor += 12
            memory_cursor = self._parse_until(node, memory_cursor, EX_END_STRUCT_CONST)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_SET_ARRAY:
            _, memory_cursor = self._child(node, memory_cursor)
            memory_cursor = self._parse_until(node, memory_cursor, EX_END_ARRAY)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_PROPERTY_CONST:
            self._read_property_pointer()
            return self._end_node(token, raw_start, memory_start, memory_cursor + 8)

        if token == EX_PRIMITIVE_CAST:
            conversion_type = self._u8()
            memory_cursor += 1
            if conversion_type == 0x46:  # ObjectToInterface includes an interface class pointer in memory.
                memory_cursor += 8
            _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token in {EX_SET_SET, EX_SET_MAP, EX_SET_CONST, EX_MAP_CONST}:
            # These forms are not currently used by the localized UI scripts,
            # but all follow the same property/header + terminated-expression
            # pattern in cooked UE5 bytecode.
            self._read_property_pointer()
            memory_cursor += 8
            if token in {EX_SET_SET, EX_SET_MAP}:
                memory_cursor = self._parse_until(
                    node,
                    memory_cursor,
                    EX_END_SET if token == EX_SET_SET else EX_END_MAP,
                )
            else:
                memory_cursor = self._parse_until(
                    node,
                    memory_cursor,
                    EX_END_SET_CONST if token == EX_SET_CONST else EX_END_MAP_CONST,
                )
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_STRUCT_MEMBER_CONTEXT:
            self._read_property_pointer()
            memory_cursor += 8
            _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_PUSH_EXECUTION_FLOW:
            field_offset = self.pos
            value = self._u32()
            self._record_code_field(node, CodeOffsetField(field_offset, value, token))
            return self._end_node(token, raw_start, memory_start, memory_cursor + 4)

        if token == EX_COMPUTED_JUMP:
            child, memory_cursor = self._child(node, memory_cursor)
            # A literal computed jump is still an absolute in-memory address.
            # Variable/expression-based computed jumps cannot be relocated from
            # serialized bytes without evaluating game logic, so leave those
            # untouched.
            if child.numeric_field is not None:
                self._record_code_field(node, child.numeric_field)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_POP_EXECUTION_FLOW_IF_NOT:
            _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token in {EX_INTERFACE_CONTEXT, EX_CROSS_INTERFACE_CAST, EX_INTERFACE_TO_OBJ_CAST, EX_FIELD_PATH_CONST}:
            _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_ADD_MULTICAST_DELEGATE:
            for _ in range(2):
                _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_BIND_DELEGATE:
            self._read_name()
            memory_cursor += 12
            for _ in range(2):
                _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_LET_VALUE_ON_PERSISTENT_FRAME:
            self._read_property_pointer()
            memory_cursor += 8
            _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_ARRAY_CONST:
            self._read_property_pointer()
            self._skip(4)  # number of elements; the stream is terminated explicitly
            memory_cursor += 12
            memory_cursor = self._parse_until(node, memory_cursor, EX_END_ARRAY_CONST)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_SOFT_OBJECT_CONST:
            raise BytecodeParseError(
                f"soft-object constant layout is not enabled for this cooked asset at raw offset {raw_start}"
            )

        if token == EX_SWITCH_VALUE:
            num_cases = self._u16()
            memory_cursor += 2
            field_offset = self.pos
            value = self._u32()
            self._record_code_field(node, CodeOffsetField(field_offset, value, token))
            memory_cursor += 4
            _, memory_cursor = self._child(node, memory_cursor)
            for _ in range(num_cases):
                _, memory_cursor = self._child(node, memory_cursor)
                field_offset = self.pos
                value = self._u32()
                self._record_code_field(node, CodeOffsetField(field_offset, value, token))
                memory_cursor += 4
                _, memory_cursor = self._child(node, memory_cursor)
            _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_ARRAY_GET_BY_REF:
            for _ in range(2):
                _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_INSTRUMENTATION_EVENT:
            event_type = self._u8()
            memory_cursor += 1
            if event_type == 0:  # InlineEvent in UE's EScriptInstrumentationType.
                self._read_name()
                memory_cursor += 12
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_CLEAR_MULTICAST_DELEGATE:
            _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_REMOVE_MULTICAST_DELEGATE:
            for _ in range(2):
                _, memory_cursor = self._child(node, memory_cursor)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        if token == EX_CALL_MULTICAST_DELEGATE:
            self._read_name()
            memory_cursor += 12
            memory_cursor = self._parse_until(node, memory_cursor, EX_END_FUNCTION_PARMS)
            return self._end_node(token, raw_start, memory_start, memory_cursor)

        raise BytecodeParseError(f"unsupported Blueprint token 0x{token:02X} at raw offset {raw_start}")


def parse_blueprint_bytecode(data: bytes) -> BlueprintBytecode:
    """Parse a complete cooked script and return relocation metadata."""

    parser = _Parser(data)
    roots: list[_Node] = []
    memory_cursor = 0
    while parser.pos < len(data):
        node = parser._parse_expr(memory_cursor)
        roots.append(node)
        memory_cursor = node.memory_end

    return BlueprintBytecode(
        storage_size=len(data),
        memory_size=memory_cursor,
        code_fields=tuple(parser.code_fields),
        textconsts=tuple(parser.textconsts),
    )
