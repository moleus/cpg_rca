"""Generate only original inputs. Small graphs are independent stars, not Java slices."""
from pathlib import Path


def star(n):
    rows = ['digraph Picnic {', '  hub [label="map"];']
    for i in range(n):
        rows += [f'  p{i} [label="Stop {i}" kind="table"];',
                 f'  hub -> p{i} [label="walk"];']
    return '\n'.join(rows) + '\n}\n'


def nested(depth):
    body = 'leaf [label=<<B>green #1</B>>]; leaf -> seed;'
    for i in range(depth):
        body = f'subgraph cluster_{i} {{ /* still inside */ {body} }} stem{i} -> tip{i};'
    return 'digraph Grove { trunk; ' + body + ' }'


def cases():
    cases = {
        "quoted": r'''digraph "A # B" {
            "fir//birch" [label="/* wind */ #7 // sun" tooltip="say \"hi\""];
            "fir//birch":west:n -> "blue # pond" [label="http://leaf/tree"];
        }''',
        "concat": r'''digraph { a [label="blue" + /* insert */ " # sky"]; }''',
        "table": '''digraph { place [label=<<TABLE><TR><TD PORT="a">#31
             // shade /* bench */ &amp; rest</TD></TR></TABLE>>];
             place:a -> sun [label=<<I>晴</I>>]; }''',
        "html_comment": '''digraph { a [label=<<B>rain</B><!-- note -->#2>]; }''',
        "defaults": '''strict graph Picnic { node [shape=box]; edge [color="tan"];
             graph [label="a # b"]; left -- right -- left; left -- left; }''',
        "mixed": '''// route
             # numbered lakes
             digraph { swim/* 1 */ -> /* 2 */fish // end
             [label="a"]; /* a */ /* b */ fish -> swim; } # after''',
        "order": '''digraph { b [x=1]; a; b [color=red]; b -> a [x=2];
            a -> b; b -> a [x=1]; a -> a; b -> a [x=1]; }''',
        "multi": 'digraph One { red -> blue; } /* s */ graph Two { tree -- leaf; }',
        "suffix": 'digraph { ripe -> pear; } digraph More { apple -> ; }',
        "brace_set": 'digraph { a -> {b; c;} -> d; e -> f; }',
        "unicode": 'digraph { "Ёлка" -> "é 茶" [label="☁ # //"]; }',
        "end_comment": 'digraph { granary; } // trail',
        "leading": '\r\n\t/* season */ # evening\r\ndigraph { rose; }\r\n',
        "continued": 'digraph { a [label="sun\\\r\n// flower"]; }',
        "split_edge": 'digraph { a \\\n -> b; }',
        "open_quote": 'digraph { apple -> beet [label="sunset]; }',
        "open_html": 'digraph { a [label=<<B>fruit</B>]; }',
        "open_block": 'digraph { a -> b; /* cloudy }',
        "missing_last": 'digraph { a -> b; b -> c;',
        "empty": '',
        "comments_only": '/* shade */\n// sun\n# last\n',
        "late": star(256).rsplit('}', 1)[0] + '  hub -> ;\n}\n',
        "picnic": '''digraph {
            m [label="METHOD", NAME="start", FULL_NAME="Park.start:void()", FILENAME="Park.java"];
            n [label="METHOD", NAME="pack", FULL_NAME="Park.pack:void()", FILENAME="Park.java"];
            c [label="CALL", NAME="pack", METHOD_FULL_NAME="Park.pack:void()", CODE="pack()"];
            p [label="CALL", NAME="println", METHOD_FULL_NAME="java.io.PrintStream.println:void(java.lang.String)", CODE="println(&quot;Picnic ready&quot;)"];
            t [label="LITERAL", CODE="&quot;Picnic ready&quot;", ARGUMENT_INDEX="1"];
            q [label="CALL", NAME="println", METHOD_FULL_NAME="java.io.PrintStream.println:void(java.lang.String)", CODE="println(&quot;Pack fruit&quot;)"];
            u [label="LITERAL", CODE="&quot;Pack fruit&quot;", ARGUMENT_INDEX="1"];
            r [label="METHOD_RETURN"]; s [label="METHOD_RETURN"];
            m -> c [label="CONTAINS"]; m -> c [label="AST"];
            c -> n [label="CALL"]; m -> r [label="AST"]; n -> s [label="AST"]; n -> s [label="CFG"];
            m -> p [label="CONTAINS"]; m -> p [label="AST"]; p -> t [label="AST"];
            m -> q [label="CONTAINS"]; m -> q [label="AST"]; q -> u [label="AST"];
            m -> q [label="CFG"]; q -> c [label="CFG"]; c -> p [label="CFG"]; p -> r [label="CFG"];
        }''',
    }
    for depth in (1, 2, 4, 6):
        cases[f"nested{depth}"] = nested(depth)
    for count in range(1, 7):
        for kind, after in [('newline', '\n# morning'), ('quote', '"//afternoon'),
                            ('block', '/*evening*/')]:
            cases[f"slash{count}_{kind}"] = (
                'digraph { oak [label="tree' + '\\' * count + after + '"]; oak -> fern; }'
            )
    for i, gap in enumerate(['', ' ', '\t', '\r', '\n', '\r\n', ' \t \r\n\t', '\f',
                             '\v', '\u00a0', '\u2003', '\u2028', '\\\n', ' ' * 128]):
        for j, comment in enumerate(['#note\n', '//note\r\n', '/*note*/']):
            cases[f"gap{i}_{j}"] = f'digraph {{ oak{gap}{comment} -> fir; }}'
    return cases


def write(folder, name, text):
    path = Path(folder, name, 'export.dot')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode('utf-8'))


if __name__ == "__main__":
    for name, value in cases().items():
        write('samples', name, value)
    for size in (1, 2, 4, 8, 16, 32, 64, 128):
        write('samples', str(size), star(size))
