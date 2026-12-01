// Extract named production functions, raw string literals and lexical call edges.
package main

import (
	"encoding/json"
	"fmt"
	"go/ast"
	"go/parser"
	"go/token"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
)

type Node struct {
	ID, File, Name  string
	Start, End      int
	Literals, Calls []string
}

func main() {
	root := os.Args[1]
	out, err := exec.Command("git", "-C", root, "ls-files", "*.go").Output()
	if err != nil {
		panic(err)
	}
	var nodes []Node
	files := map[string]bool{}
	for _, p := range strings.Split(strings.TrimSpace(string(out)), "\n") {
		path := "/" + p + "/"
		if strings.HasSuffix(p, "_test.go") || strings.Contains(path, "/vendor/") || strings.Contains(path, "/testdata/") || strings.Contains(path, "/examples/") {
			continue
		}
		files[p] = true
		set := token.NewFileSet()
		tree, err := parser.ParseFile(set, filepath.Join(root, p), nil, 0)
		if err != nil {
			panic(err)
		}
		for _, decl := range tree.Decls {
			f, ok := decl.(*ast.FuncDecl)
			if !ok || f.Body == nil {
				continue
			}
			start, end := set.Position(f.Pos()).Line, set.Position(f.End()).Line
			n := Node{ID: fmt.Sprintf("%s:%d:%s", p, start, f.Name.Name), File: p, Name: f.Name.Name, Start: start, End: end}
			ast.Inspect(f.Body, func(a ast.Node) bool {
				switch x := a.(type) {
				case *ast.BasicLit:
					if x.Kind == token.STRING {
						if s, e := strconv.Unquote(x.Value); e == nil {
							n.Literals = append(n.Literals, s)
						}
					}
				case *ast.CallExpr:
					switch h := x.Fun.(type) {
					case *ast.Ident:
						n.Calls = append(n.Calls, h.Name)
					case *ast.SelectorExpr:
						n.Calls = append(n.Calls, h.Sel.Name)
					}
				}
				return true
			})
			nodes = append(nodes, n)
		}
	}
	json.NewEncoder(os.Stdout).Encode(map[string]interface{}{"files": len(files), "methods": nodes})
}
