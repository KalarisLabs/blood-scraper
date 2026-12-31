"""Deterministic extraction metrics over the Markdown protocol."""
from collections import Counter
from html import escape
from html.parser import HTMLParser
from statistics import mean
import re


def word_scores(prediction, reference):
    """WCXB word-multiset precision, recall and F1."""
    predicted = Counter(re.findall(r"\w+", prediction.lower()))
    expected = Counter(re.findall(r"\w+", reference.lower()))
    overlap = sum((predicted & expected).values())
    if not predicted and not expected:
        return dict(precision=1.0, recall=1.0, f1=1.0)
    precision = overlap / sum(predicted.values()) if predicted else 0.0
    recall = overlap / sum(expected.values()) if expected else 0.0
    return dict(precision=precision, recall=recall,
                f1=2 * overlap / (sum(predicted.values()) + sum(expected.values())))


def snippet_rate(text, snippets):
    lowered = text.lower()
    return mean(snippet.lower() in lowered for snippet in snippets) if snippets else None


def edit_distance(left, right):
    """Myers bit-vector Levenshtein distance over Unicode code points."""
    if left == right:
        return 0
    if len(left) > len(right):
        left, right = right, left
    if not left:
        return len(right)
    masks = {}
    for index, char in enumerate(left):
        masks[char] = masks.get(char, 0) | (1 << index)

    mask = (1 << len(left)) - 1
    positive, negative = mask, 0
    high_bit = 1 << (len(left) - 1)
    distance = len(left)
    for char in right:
        matches = masks.get(char, 0)
        vertical = matches | negative
        horizontal = (((matches & positive) + positive) ^ positive) | matches
        positive_horizontal = negative | ~(horizontal | positive)
        negative_horizontal = positive & horizontal
        distance += bool(positive_horizontal & high_bit) - bool(negative_horizontal & high_bit)
        positive_horizontal = (positive_horizontal << 1) | 1
        negative_horizontal <<= 1
        positive = (negative_horizontal | ~(vertical | positive_horizontal)) & mask
        negative = (positive_horizontal & vertical) & mask
    return distance


def edit_score(left, right):
    size = max(len(left), len(right))
    return 1 - edit_distance(left, right) / size if size else None


FENCE = re.compile(r"^[ \t]*(?:(?P<list>[-+*]|[0-9]{1,9}[.)])[ \t]+)?(?P<mark>`{3,}|~{3,})(?P<info>[^\n]*)", re.M)
# The remainder accepts extra indentation. A fixed prefix avoids backtracking across lines.
INDENTED = re.compile(r"\n\s*\n((?:(?: {4}|\t)[^\n]*(?:\n|$)){2,})(?=\n\s*\n|$)")
NON_CODE = re.compile(r"^\s*(?:[-•*]|\d+\.)\s|\$[\d,]|\b(?:million|billion|thousand)\b", re.I | re.M)
INLINE_CODE = re.compile(r"`[^`]*`")
FORMULA = re.compile(r"(?<!\\)\$\$(.*?)(?<!\\)\$\$|(?<!\\)\\\[(.*?)(?<!\\)\\\]|(?<!\\)\\\((.*?)(?<!\\)\\\)", re.S)
INLINE_FORMULA = re.compile(r"(?<!\\)\$(.*?)(?<!\\)\$", re.S)
HTML_TABLE = re.compile(r"<(/?)table(?:\s[^>]*?)?>", re.I)
PIPE_SEPARATOR = re.compile(r":?-{3,}:?")


def fenced_sections(markdown):
    start, marker = 0, ""
    for match in FENCE.finditer(markdown):
        mark, info = match.group("mark", "info")
        if not marker:
            if mark.startswith("`") and "`" in info:
                continue
            yield False, markdown[start:match.start()]
            start, marker = match.end() + 1, mark
        elif mark.startswith(marker) and not match["list"] and not info.strip():
            yield True, markdown[start:match.start()].removesuffix("\n").removesuffix("\r")
            start, marker = match.end(), ""
    end = markdown[start:]
    yield bool(marker), end.removesuffix("\n").removesuffix("\r") if marker else end


def formulas(text):
    found, start = [], 0
    for match in FORMULA.finditer(text):
        found.extend(INLINE_FORMULA.findall(text, start, match.start()))
        found.append(match[match.lastindex])
        start = match.end()
    found.extend(INLINE_FORMULA.findall(text, start))
    return "\n".join(x.strip() for x in found if x.strip())


def html_tables(text):
    """Find complete outer HTML tables, retaining nested tables."""
    depth, start = 0, 0
    for match in HTML_TABLE.finditer(text):
        if not match[1]:
            if depth == 0:
                start = match.start()
            depth += 1
        elif depth:
            depth -= 1
            if depth == 0:
                yield text[start:match.end()]


def cells(line):
    return [part.strip() for part in line.strip().removeprefix("|").removesuffix("|").split("|")]


def pipe_tables(text):
    block = []
    for line in [*text.splitlines(), ""]:
        if "|" in line:
            block.append(cells(line))
            continue
        for index in range(1, len(block)):
            if all(PIPE_SEPARATOR.fullmatch(cell) for cell in block[index]):
                rows = [block[index - 1], *block[index + 1:]]
                table = ["<table>"]
                for row_index, row in enumerate(rows):
                    tag = "th" if row_index == 0 else "td"
                    table.append("<tr>" + "".join(f"<{tag}>{escape(cell, quote=False)}</{tag}>" for cell in row) + "</tr>")
                yield "".join(table) + "</table>"
                break
        block.clear()


def parts(markdown):
    code, prose = [], []
    for is_code, text in fenced_sections(markdown):
        if is_code:
            if text:
                code.append(text)
        else:
            prose.append(text)
            for match in INDENTED.finditer(text):
                block = match[1]
                if not NON_CODE.search(block):
                    code.append("\n".join(line[1:] if line.startswith("\t") else line[4:]
                                          for line in block.splitlines() if line.strip()))
    prose = "".join(prose)
    no_inline_code = INLINE_CODE.sub("", prose)
    # The toolkit collects raw HTML tables before Markdown pipe tables.
    html = list(html_tables(no_inline_code))
    pipes = list(pipe_tables(prose))
    table = "\n".join(html) if html else "".join(pipes)
    return dict(text_edit=markdown, code_edit="\n".join(code),
                formula_edit=formulas(no_inline_code), table_edit=table)


# Table trees use ordered HTML elements as nodes. Section groups are transparent.
TABLE_GROUPS = {"tbody", "thead", "tfoot"}
VOID_ELEMENTS = set("area base br col embed hr img input link meta param source track wbr".split())


class TableTree(HTMLParser):
    def __init__(self):
        super().__init__()
        self.open_tags = []
        self.nodes = []
        self.root = None

    def handle_starttag(self, tag, attrs):
        if tag in TABLE_GROUPS:
            return
        node = (tag, [], [])
        if self.nodes:
            self.nodes[-1][2].append(node)
        elif self.root is None and tag == "table":
            self.root = node
        else:
            return
        if tag not in VOID_ELEMENTS:
            self.open_tags.append(tag)
            self.nodes.append(node)

    def handle_endtag(self, tag):
        if tag in self.open_tags:
            index = len(self.open_tags) - 1 - self.open_tags[::-1].index(tag)
            del self.open_tags[index:]
            del self.nodes[index:]

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self.handle_endtag(tag)

    def handle_data(self, data):
        if data.strip():
            for node in self.nodes:
                node[1].append(data.strip())


def postorder(root):
    labels, leftmost = [None], [0]

    def visit(node):
        tag, text, children = node
        left = len(labels)
        for child in children:
            visit(child)
        labels.append((tag, "".join(text)))
        leftmost.append(left)

    visit(root)
    # One keyroot per distinct leftmost leaf, using its last postorder index.
    keyroots = {leaf: i for i, leaf in enumerate(leftmost) if i}
    return labels, leftmost, sorted(keyroots.values())


def rename_cost(left, right):
    if left[0] != right[0]:
        return 1
    if not left[1] or not right[1]:
        return max(len(left[1]), len(right[1]))
    return edit_distance(left[1], right[1]) / max(len(left[1]), len(right[1]))


def tree_distance(left, right):
    """Zhang–Shasha ordered tree edit distance, with WebMainBench node costs."""
    x, leaves_x, roots_x = postorder(left)
    y, leaves_y, roots_y = postorder(right)
    edits = [[0.0] * len(y) for _ in x]
    for i in roots_x:
        start_x = leaves_x[i]
        for j in roots_y:
            start_y = leaves_y[j]
            width = j - start_y + 2
            forest = [list(range(width))]
            for a in range(start_x, i + 1):
                row_index = a - start_x + 1
                row = [row_index]
                forest.append(row)
                for b in range(start_y, j + 1):
                    col_index = b - start_y + 1
                    cost = min(forest[-2][col_index] + 1, row[-1] + 1)
                    if leaves_x[a] == start_x and leaves_y[b] == start_y:
                        cost = min(cost, forest[-2][col_index - 1] + rename_cost(x[a], y[b]))
                        edits[a][b] = cost
                    else:
                        cost = min(cost, forest[leaves_x[a] - start_x][leaves_y[b] - start_y] + edits[a][b])
                    row.append(cost)
    return edits[-1][-1], max(len(x), len(y)) - 1


def table_teds(left, right):
    if not left or not right:
        return 0.0 if left or right else None
    if left == right:
        return 1.0
    a, b = TableTree(), TableTree()
    a.feed(left)
    b.feed(right)
    if a.root is None or b.root is None:
        return 0.0 if a.root or b.root else None
    distance, nodes = tree_distance(a.root, b.root)
    return max(0.0, 1 - distance / nodes)


def fine_grained(prediction, reference):
    """WebMainBench-545 fine-grained metrics, with deterministic pattern splitting."""
    predicted, expected = parts(prediction), parts(reference)
    scores = {key: edit_score(predicted[key], expected[key]) for key in expected}
    scores["table_TEDS"] = table_teds(predicted["table_edit"], expected["table_edit"])
    return scores
