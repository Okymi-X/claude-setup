"""Exact symbol extraction with tree-sitter (optional backend).

Grammars are loaded cache-only: this module never touches the network. `scripts/install.sh`
downloads them once. When the library or a grammar is missing, `symbols()` returns None and
the caller falls back to pattern extraction."""
import os

try:
    import tree_sitter as ts
    import tree_sitter_language_pack as tslp
except ImportError:  # optional dependency
    ts = tslp = None

EXT = {
    ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript", ".jsx": "javascript",
    ".ts": "typescript", ".mts": "typescript", ".cts": "typescript", ".tsx": "tsx",
    ".go": "go", ".rs": "rust", ".java": "java", ".kt": "kotlin", ".kts": "kotlin", ".scala": "scala",
    ".c": "c", ".h": "cpp", ".cc": "cpp", ".cpp": "cpp", ".cxx": "cpp", ".hpp": "cpp", ".hh": "cpp",
    ".cs": "csharp", ".php": "php", ".swift": "swift", ".dart": "dart", ".rb": "ruby", ".lua": "lua",
    ".sh": "bash", ".bash": "bash",
}
SUPPORTED = sorted(set(EXT.values()) | {"python"})
KINDS = {"function": "function", "method": "method", "class": "class", "interface": "class", "struct": "type",
         "enum": "type", "type": "type", "trait": "type", "module": "class", "object": "class", "impl": "impl"}
PARAM_TYPES = {"parameters", "formal_parameters", "parameter_list", "function_parameters", "formal_parameter_list",
               "method_parameters", "lambda_parameters", "parameter_clause", "function_value_parameters", "class_parameters"}
BRANCH_TYPES = {
    "if_statement", "if_expression", "elif_clause", "else_if_clause", "if_let_expression", "if_modifier", "unless", "unless_modifier",
    "elsif", "if", "conditional", "for_statement", "for_in_statement", "for_range_loop", "enhanced_for_statement", "for_expression",
    "foreach_statement", "while_statement", "while_expression", "while_modifier", "until", "do_statement", "loop_expression", "repeat_statement",
    "case_statement", "switch_case", "switch_section", "expression_case", "type_case", "case_clause", "match_arm", "when_entry", "when",
    "catch_clause", "except_clause", "rescue", "conditional_expression", "ternary_expression", "guard_statement",
}
SKIP_NODES = {"package_clause", "package_declaration", "namespace_declaration"}
BOOL_OPS = {"&&", "||", "and", "or", "??"}
NON_PARAMS = {"self", "this", "&self", "&mut self", "comment", "(", ")", ","}
_loaded = {}


def available():
    return ts is not None


def language_for(path):
    return EXT.get(os.path.splitext(path)[1].lower())


def _load(lang):
    """(Parser, Query) for a cached grammar, or None. Never downloads."""
    if lang in _loaded:
        return _loaded[lang]
    entry = None
    try:
        language = tslp.get_language_cache_only(lang)
        source = tslp.get_tags_query(lang)
        if language is not None and source:
            entry = (ts.Parser(language), ts.Query(language, source))
    except Exception:  # missing grammar or incompatible query: fall back to patterns
        entry = None
    _loaded[lang] = entry
    return entry


def _params(node):
    """Count declared parameters: the first parameter list under the definition, outside its body."""
    direct = node.child_by_field_name("parameters")
    if direct is not None:
        stack = [direct]
    else:
        body = node.child_by_field_name("body")
        stack = [c for c in node.children if c != body]
    while stack:
        n = stack.pop(0)
        if n.type in PARAM_TYPES or n.type.endswith("parameter_list"):
            return len([c for c in n.named_children if c.type != "comment" and c.text.decode(errors="replace").strip() not in NON_PARAMS])
        if n.type not in ("block", "compound_statement", "statement_block", "class_body", "declaration_list"):
            stack.extend(n.children)
    return 0


def _complexity(node):
    count, stack = 1, [node]
    while stack:
        n = stack.pop()
        if not n.is_named:
            pass  # keyword tokens such as `if` are not branches; their statement node is
        elif n.type in BRANCH_TYPES:
            count += 1
        elif n.type in ("binary_expression", "boolean_operator", "binary_operator", "binary") and any(c.type in BOOL_OPS for c in n.children):
            count += 1
        stack.extend(n.children)
    return count


def _definition(captures):
    for key, nodes in captures.items():
        if key.startswith("definition."):
            kind = KINDS.get(key.split(".", 1)[1])
            if kind and nodes:
                return kind, nodes[0]
    return None, None


def symbols(path, text, make):
    """[make(name, kind, start, end, params, complexity, signature, parent)] or None when unavailable."""
    lang = language_for(path)
    if not (ts and lang):
        return None
    loaded = _load(lang)
    if not loaded:
        return None
    parser, query = loaded
    tree = parser.parse(text.encode("utf-8", errors="replace"))
    out, seen = [], set()
    for _, caps in ts.QueryCursor(query).matches(tree.root_node):
        kind, node = _definition(caps)
        names = caps.get("name")
        if not kind or not names or node.type in SKIP_NODES or (node.start_byte, node.end_byte) in seen:
            continue
        seen.add((node.start_byte, node.end_byte))
        scope = caps.get("_scope")
        callable_ = kind in ("function", "method")
        end = node.end_point.row + (1 if node.end_point.column else 0)
        out.append(make(names[0].text.decode(errors="replace"), kind, node.start_point.row + 1, max(end, node.start_point.row + 1),
                        _params(node) if callable_ else 0, _complexity(node) if callable_ else 1,
                        node.text.decode(errors="replace").split("\n", 1)[0].strip()[:160],
                        scope[0].text.decode(errors="replace").split("::")[-1] if scope else ""))
    return out
