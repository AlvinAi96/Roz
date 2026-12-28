"""仅处理待记录的副本，不读取本机凭据，也不改动实际请求。"""

import re

_MASK = "[REDACTED]"
# 匹配字段末尾，兼容 apiKey、X-API-Key、OPENAI_API_KEY 等写法。
# 不匹配 key、tokens、token_usage 等操作参数和计量字段。
_FIELD = (
    r"(?:api|private|secret)[ ._-]?key|access[ ._-]?key(?:[ ._-]?id)?|"
    r"authorization|cookie|password|passwd|pwd|passphrase|secret|token|credentials?"
)
_SENSITIVE = re.compile(rf"(?:{_FIELD})\Z", re.I)
# 诊断中可能嵌套 HTTP 头、环境变量、查询串或 JSON / Python 字符串。
_ASSIGNMENT = re.compile(
    rf"(?P<query>[?&][a-z0-9_.-]*?)?(?P<name>{_FIELD}|"
    r"(?<=[?&])(?:key|sig|(?:x-amz-|x-goog-)?signature))"
    r"""(?:\\*["'])?[ \t]*[:=：][ \t]*""",
    re.I,
)
_QUOTED = re.compile(r""""(?:[^"\\]|\\.)*"?|'(?:[^'\\]|\\.)*'?""")
_ESCAPED = re.compile(r"""(?P<quote>\\+["']).*?(?:(?P=quote)|$)""")
_HEADER = re.compile(r"""[^\r\n"']+""")
_PARAM = re.compile(r"""\[REDACTED\]|[^\s&#'"<>]+""")
_VALUE = re.compile(r"""\[REDACTED\]|[^\s,;'"<>\]})，。；]+""")
_BEARER = re.compile(r"\bbearer[ \t]+[a-z0-9._~+/=-]+", re.I | re.ASCII)
_OPAQUE = re.compile(r"[\w~+/-][\w.~+/-]{6,}[\w~+/-]=*", re.ASCII)
_USERINFO = re.compile(r"://[^\s/?#@]+@")
_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)",
    re.S,
)
_STANDALONE = re.compile(
    r"(?<![a-zA-Z0-9])(?:sk-[\w-]{8,}|(?:gh[pousr]_|github_pat_|glpat-|hf_)[\w-]{10,}"
    r"|(?:AKIA|ASIA)[A-Z0-9]{16}|eyJ[\w-]+\.[\w-]+\.[\w-]+)",
    re.ASCII,
)


def _text(text):
    if "PRIVATE KEY-----" in text:
        text = _PRIVATE_KEY.sub(_MASK, text)
    if "://" in text and "@" in text:
        text = _USERINFO.sub("://" + _MASK + "@", text)
    if " " in text or "\t" in text:
        text = _BEARER.sub("Bearer " + _MASK, text)
    if len(text) >= 11:
        text = _STANDALONE.sub(_MASK, text)
    if not (":" in text or "=" in text or "：" in text):
        return text
    parts = []
    end = 0
    for field in _ASSIGNMENT.finditer(text):
        start = field.end()
        if field.start() < end:
            continue
        # 引号内的值可能含空格或转义引号。Cookie 也可能含多项和分号。
        pattern = _VALUE
        if field["query"]:
            pattern = _PARAM
        elif field["name"].lower() in ("cookie", "authorization"):
            pattern = _HEADER
        if value := _ESCAPED.match(text, start):
            quote = value["quote"]
        elif value := _QUOTED.match(text, start):
            quote = text[start]
        else:
            value = pattern.match(text, start)
            quote = ""
        if value:
            parts.append(text[end:start])
            parts.append(quote + _MASK + quote)
            end = value.end()
    return "".join(parts) + text[end:] if parts else text


def _copy(value, mask_field, clean_text):
    if isinstance(value, dict):
        return {
            key: mask_field(child)
            if _SENSITIVE.search(str(key))
            else _copy(child, mask_field, clean_text)
            for key, child in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_copy(child, mask_field, clean_text) for child in value]
    if isinstance(value, str):
        return clean_text(value)
    return value


def redact(value):
    """先遮盖敏感字段和文本凭据，再清除同一条记录中原样回显的令牌。"""
    tokens = set()

    def mask_field(child):
        if isinstance(child, str):
            token = re.sub(r"(?i)^(?:bearer|basic)\s+", "", child.strip())
            if _OPAQUE.fullmatch(token) and token not in _MASK:
                tokens.add(token)
        return _MASK

    result = _copy(value, mask_field, _text)
    if not tokens:
        return result

    def remove_echo(text):
        return _OPAQUE.sub(lambda m: _MASK if m[0] in tokens else m[0], text)

    return _copy(result, mask_field, remove_echo)
