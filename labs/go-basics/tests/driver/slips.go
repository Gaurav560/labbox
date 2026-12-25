package main

// What beginners write out of habit, from another language or from a maths book, or with one letter wrong, and one plain
// sentence for each. For these the compiler's own words lead somewhere else.

import (
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strings"
)

var inAnyQuotes = regexp.MustCompile("\"(?:\\\\.|[^\"\\\\])*\"|`[^`]*`|'(?:\\\\.|[^'\\\\])'")

// bare is a line without what stands in its quotes, and without a comment at its end.
func bare(line string) string {
	line, _, _ = strings.Cut(inAnyQuotes.ReplaceAllString(line, `""`), "//")
	return strings.TrimSpace(line)
}

const (
	signs     = "Go has signs for these words: && means and, || means or, ! means not."
	threePart = "A loop that counts has three parts: for i := 0; i < 3; i++ {"
	header    = "func double(n int) int {"
	types     = `int|string|float64|float|double|bool|boolean|char|String|long|auto`
	basic     = `int|string|float64|bool|\[\]\w+`
	noAssert  = "Go's tests have no assert. Compare with an if, and call t.Errorf when the two differ."
	receiver  = "A method has its receiver in round brackets of its own, in front of the name: func (x Type) Name( )."
)

// slips are looked at in this order. text is what the compiler says, line what the learner's line looks like, and $1 and
// $2 in the sentence are the groups of line.
var slips = func() []struct{ text, line, sentence string } {
	const syntax = `^syntax error|^expected ` // go test words it in its own way: expected ';', found t
	return []struct{ text, line, sentence string }{
		{`^invalid character U\+0023`, ``, "A comment begins with // in Go."},
		{`^invalid character U\+003F`, ``, "Go has no question with ? and :. Write an if."},
		{``, `[²³]`, "Go has no small 2 for a square. Multiply: x * x."},
		{syntax, `^struct \w+`, "In Go the name goes in the middle: type Name struct {"},
		{syntax, `^(?:class|record|type \w+ class)\b`, "Go has no classes. What belongs together goes into a struct: type Name struct {"},
		{syntax, `\bimplements\b`, "Go has no word implements: a type keeps a promise by having the methods, and nobody has to say so."},
		{`unexpected \{ in type declaration`, `^type \w+\s*\{`, "The word struct goes between the name and the {: type Name struct {"},
		{`comma in struct type`, ``, "Every field of a struct goes on a line of its own, without a comma after it."},
		{`expected field name or embedded type`, `^func\b`, "A method goes outside the struct. " + receiver},
		{`unexpected :, expected type|unexpected : in parameter list`, `(\w+)\s*:\s*(\w+)`, "Only a space goes between a name and its type: $1 $2."},
		{syntax, `^func \w+\.\w+\s*\(`, receiver},
		{`in parameter list`, `[(,]\s*\*(\w+)\s+(` + basic + `)\b`, "The star belongs to the type: $1 *$2."},
		{syntax, `\w->\w`, "Go writes a dot in place of ->, for a pointer too."},
		{syntax, `\w\*\s*(?:[=,;]|$)`, "The star goes in front of the name, not after it."},
		{`^syntax error: unexpected name x at end of statement`, `[\w)]\s+x\s+[\w(]`, "To multiply, write *."},
		{`cannot use .* as value`, `^for\s+\w+\s*,\s*\w+\s*:=\s*(?:[^r\s]|r[^a])`, "The word range is missing: for _, x := range list {"},
		{syntax, `(?i)^for ?each\b`, "Go's only loop word is for. Through a slice it goes like this: for _, x := range list {"},
		{syntax, `^var\s+(\w+)$`, "The type comes after the name: var $1 int. Or leave out var, and write $1 := and the value."},
		{syntax, `^(?:public|private|static|def|function|fun|fn|void)\b`, "In Go a function begins with the word func. Then come its name, the parameters, and the type of the result: " + header},
		{syntax, `^func \w+ \w+\s*\(`, "The type of the result comes after the round brackets, and not in front of the name: " + header},
		{syntax, `^func .*\)\s*(?:->|=>|:)\s*\w+`, "The type of the result comes right after the round brackets, with nothing in between: " + header},
		{`^syntax error: unexpected name \w+, expected \($|^expected '\(', found \w+$`, `^func \w+\s*\(`, "A function begins here, and the one above it is still open. Is a } missing there? (Inside a function Go has no second one with a name.)"},
		{syntax, `^for\s+(?:var|let|` + types + `)\s`, "The first part of a for makes its variable with :=, and no word in front: for i := 0; i < 3; i++ {"},
		{`expected :$`, `^case\b`, "A colon comes after the question of a case, not a brace."},
		{syntax, `\bmap\[\s*\w+\s*,`, "The type of the keys goes inside the brackets, and the type of the values after them: map[string]int."},
		{`.`, `\w\[[^\]]*\.\.[^\]]*\]`, "Part of a slice is written with a colon: numbers[0:n]."},
		{syntax, `^(?:let|val|` + types + `)\s+(\w+)\s*:?==?(?:[^=]|$)`, "Go makes a new variable with :=, and no word in front of its name: $1 := and then the value."},
		{syntax, `^(?:let|val|` + types + `)\s+(\w+)\s*;?$`, "A new variable without a value begins with the word var, and its type comes last: var $1 int."},
		{`at end of statement$`, `^(\w+)\s+(int|string|float64|bool)\s*(?::?=|$)`, "With its type, a new variable begins with the word var: var $1 $2. Or leave the type out: $1 := and then the value."},
		{syntax, `^var\s+\w+(?:\s+\S+)?\s*==`, "One = puts a value into a variable. == asks whether two values are equal."},
		{syntax, `^\d+[A-Za-z_]\w*\s*:?=`, "A name cannot begin with a digit."},
		{syntax, `\bPrint\w*\s+[\w"]`, "What is printed stands in round brackets: fmt.Println( )."},
		{syntax, `\belif\b`, "Go has no elif. Write else if."},
		{`^syntax error: else must be followed by`, ``, "else has no question of its own. For one more question, write else if."},
		{syntax, `^(?:\}\s*)?(?:if|else|for)\b.*:$`, "Go has no colon there. The lines that belong together go between { and }."},
		{syntax, `\b(?:await|async)\b`, "Go has no await. The word go starts a call, and a sync.WaitGroup or a channel waits for it."},
		{syntax, `^var\s+(\w+)\s*:=`, "var and := do not go together: either $1 := and a value, or var $1 and its type."},
		{syntax, `\bthen\b`, "Go has no word then: after the question comes {."},
		{syntax, `^for\b.*\bdo\b`, "Go has no word do there: after the last part of the for comes {."},
		{syntax, `\bnot\s+[\w(]`, signs},
		{syntax, `[\w)\]"]\s+(?:and|or)\s+[\w(!"]`, signs},
		{`cannot use assignment|operator !|^syntax error`, `[^=!<>:]=!\s*[\w(]`, "Not equal is written !=."},
		{syntax, `\w\s*<>\s*[\w"]`, "Not equal is written !=."},
		{syntax, `=<`, "Smaller or equal is written <=, with the = last."},
		{syntax, `=>`, "Larger or equal is written >=, with the = last."},
		{`at end of statement$`, `\((?:int|float64|string)\)\s*\w`, "In Go the type comes first, and the value in the round brackets: float64(n)."},
		{`in argument list`, `\w\((?:[^()]*,\s*)?(?:(?:int|string|float64|bool|\[\]\w+)\s+\w|[^(),]+\s(?:int|string|float64|bool|\[\]\w+)\s*[,)])`, "A call has only the values, without their types. The types belong in the first line of the function."},
		{syntax, `(?:\+\+|--)\w`, "Go writes the signs after the name: i++, on a line of its own or as the last part of a for."},
		{syntax, `=\s*\w+\s*(?:\+\+|--)`, "i++ is a whole instruction in Go, and nothing comes back from it: write it alone, without an = in front."},
		{syntax, `\brange\s*\(.*,`, "range has no start and no end. " + threePart},
		{``, `\d\.\.\.?\w`, "Go has no 1..n. " + threePart},
		{`^syntax error: unexpected newline, expected \{ after`, ``, "The { goes at the end of this line, not on the next one."},
		{syntax, `^assert\b`, noAssert},
		{syntax, `^(throw|raise)\b`, "Go has no word $1. An error is a value, and return gives it back."},
		{syntax, `^(?:\}\s*)?(?:try|catch|except)\b`, "Go has no try and no catch. The error is the last result of a call, and an if looks at it."},
		{syntax, `\bmap\s*\{`, "A map names the type of its keys and the type of its values: map[string]int{}."},
		{syntax, `\bnew\s+\w`, "Go needs no new for that. A map is made with map[string]int{}, and a struct with its name and {}."},
		{`^undefined: sort$`, `\bsort\(`, "sort is a package. sort.Strings( ) sorts texts, and slices.Sort( ) any slice."},
		{`mismatched types \[\]`, `\+=`, "A slice does not grow with +=. append gives the longer one back: x = append(x, item)."},
		{`^non-boolean condition`, `^(?:\}\s*else\s+)?if\s+!?\(?err\)?\s*\{`, "An error is not true or false. Ask whether there is one: err != nil."},
		{`undefined: |in parameter list`, `^func .*[(,]\s*(\w+)\[\]\s+(\w+)`, "The name comes first, then its type, and a slice has its brackets in front: $2 []$1."},
		{syntax, `=\s*\{`, "What kind of list it is comes before the {, like []string{ or []struct{ ... }{."},
		{`.`, `\{\s*(\w+)\s*=\s*[^=]`, "A colon comes after a field's name: {$1: and then the value."},
		{`^syntax error: unexpected .*, expected \{|^expected '?[;{]'?, found`, `^(?:\}\s*else\s+)?(?:if|for)\b[^{]*$`, "In Go an if and a for always have braces, also around a single line: a { at the end of this line, and a } below."},
	}
}()

// habit explains a problem with what the learner's line looks like. "" when it is none of these slips.
func habit(dir string, p problem, text string) (hint string) {
	defer func() {
		if recover() != nil {
			hint = "" // a hint must never stop Check
		}
	}()
	line, lines := bare(sourceLine(dir, p)), source(dir, p)
	isSyntax := strings.HasPrefix(text, "syntax error") || strings.HasPrefix(text, "expected ") && !strings.HasPrefix(text, "expected declaration")
	if isSyntax && p.line > 1 && p.line <= len(lines) && withoutBrace.MatchString(bare(lines[p.line-2])) {
		return "The line above it has no {. In Go an if and a for always have braces: a { at the end of their line, and a } below."
	}
	if strings.HasSuffix(text, "expected expression") && p.line > 1 && p.line <= len(lines) && regexp.MustCompile(`[^-+][-+*/%]$`).MatchString(bare(lines[p.line-2])) {
		return "The line above it ends with a sign, and nothing follows it. (% is not a percent sign in Go: it gives what is left over in a division.)"
	}
	if isSyntax && p.line > 1 && p.line <= len(lines) && regexp.MustCompile(`^(?:\}\s*)?try\s*\{`).MatchString(bare(lines[p.line-2])) {
		return "Go has no try and no catch. The error is the last result of a call, and an if looks at it."
	}
	if strings.HasSuffix(text, "outside function body") && p.line > 1 && regexp.MustCompile(`^func\b[^{]*$`).MatchString(bare(lines[p.line-2])) {
		return "The line above it has no {. What a function does goes between { and }."
	}
	for _, s := range slips {
		if at := regexp.MustCompile(s.line).FindStringSubmatchIndex(line); at != nil && regexp.MustCompile(s.text).MatchString(text) {
			return string(regexp.MustCompile(s.line).ExpandString(nil, s.sentence, line, at))
		}
	}
	for _, m := range typeFirst.FindAllStringSubmatch(line, -1) { // int n, int* a, *int a, (Wallet w)
		if text == "undefined: "+m[5] || strings.Contains(text, "unexpected name "+m[5]+" in parameter list") {
			star := ""
			if m[1]+m[3]+m[4] != "" {
				star = "*"
			}
			return fmt.Sprintf("In Go the name comes first, and its type after it: %s %s%s.", m[5], star, m[2])
		}
	}
	switch {
	case isSyntax && strings.HasSuffix(strings.TrimRight(text, "'"), ")") && strings.Count(line, "(") > strings.Count(line, ")"):
		return "A round bracket opens on this line and never closes: a ) is missing."
	case strings.HasPrefix(text, "syntax error: unexpected )") && strings.Count(line, ")") > strings.Count(line, "("):
		return "There is one closing bracket ) too many on this line."
	case isSyntax:
		return misspeltWord(line, lines)
	}
	if m := assignedConst.FindStringSubmatch(text); m != nil && regexp.MustCompile(`\bconst\s+`+m[1]+`\b`).MatchString(strings.Join(lines, "\n")) {
		return fmt.Sprintf("%s is a const, and a const never changes. Make it with := and it is a variable.", m[1])
	}
	if m := typeField.FindStringSubmatch(text); m != nil {
		for i := min(p.line, len(lines)) - 1; i >= 0; i-- {
			if funcLine.MatchString(lines[i]) {
				if namelessReceiver.MatchString(lines[i]) {
					return "The receiver has no name yet. One belongs in front of its type, and " + m[1] + " belongs to that name."
				}
				break
			}
		}
	}
	if m := noField.FindStringSubmatch(text); m != nil {
		return nearField(lines, m[1], m[2], m[3])
	}
	if m := ofType.FindStringSubmatch(text); m != nil && declares(lines, m[1]) != "" {
		return m[1] + " is the name of a type. Ask one single value, by the name of its variable."
	}
	if m := undefinedName.FindStringSubmatch(text); m != nil {
		return nearName(dir, p, m[1])
	}
	return ""
}

var (
	typeField        = regexp.MustCompile(`^operand for field selector (\w+) must be value of type`)
	namelessReceiver = regexp.MustCompile(`^func \(\s*\*?[A-Z]\w*\s*\)`)
	noField          = regexp.MustCompile(`^([\w.\[\]]+)\.(\w+) undefined \(type (.+) has no field or method \w+\)$`)
	ofType           = regexp.MustCompile(`arguments in call to ([A-Z]\w*)\.\w+,`)
)

// declares gives back what stands in the braces of a type of the learner's, with the word struct or interface in front.
func declares(lines []string, name string) string {
	m := regexp.MustCompile(`(?m)^type ` + regexp.QuoteMeta(name) + ` ((?:struct|interface)\s*\{[^}]*)\}`).FindStringSubmatch(strings.Join(lines, "\n"))
	if m == nil {
		return ""
	}
	return m[1]
}

// nearField explains value.field when the type of the value has no such field.
func nearField(lines []string, value, field, typ string) string {
	plain := strings.TrimPrefix(typ, "*")
	if regexp.MustCompile(`^\*(?:int|string|float64|bool)$`).MatchString(typ) {
		return value + " is a pointer, an address. *" + value + " is the value that lies there."
	}
	what := declares(lines, plain)
	if strings.HasPrefix(typ, "struct{") { // a table's rows have a type without a name
		what, plain = strings.TrimSuffix(typ, "}"), "row"
	}
	if plain == "testing.T" {
		return "Compare with an if, and report the difference with t.Error, t.Errorf or t.Fatal."
	}
	if strings.HasPrefix(what, "interface") {
		return fmt.Sprintf("All that is known of a %s is what its interface promises, whatever kind it is. Ask it for that.", plain)
	}
	if what == "" {
		return ""
	}
	var names []string
	for _, line := range strings.Split(what[strings.Index(what, "{")+1:], "\n") {
		for _, part := range strings.Split(bare(line), ";") {
			names = append(names, word.FindAllString(regexp.MustCompile(`\s+\S+$`).ReplaceAllString(strings.TrimSpace(part), ""), -1)...)
		}
	}
	for _, n := range names {
		if near(n, field) {
			return fmt.Sprintf("Did you mean %s.%s?", value, n)
		}
	}
	if len(names) == 0 {
		return ""
	}
	return fmt.Sprintf("What a %s holds: %s.", plain, strings.Join(names, ", "))
}

var (
	withoutBrace  = regexp.MustCompile(`^(?:if|for)\b[^{]*[\w)"\]+]$`) // a line that ends with && goes on below
	typeFirst     = regexp.MustCompile(`(?:[(,]\s*|^)(\*?)(int|string|float64|bool|\[\]\w+|[A-Z]\w*)(\*?)\s+(\*?)(\w+)\s*(?:[,)]|$)`)
	assignedConst = regexp.MustCompile(`^cannot assign to (\w+) \(`)
	word          = regexp.MustCompile(`[A-Za-z_]\w*`)
	firstWord     = regexp.MustCompile(`^(?:\}\s*)?([A-Za-z_]\w*)\s+[\w"({!]`) // not of types := ..., that is a name of the learner's
)

var keywords = []string{"return", "for", "if", "else", "func", "var", "const", "import", "package", "switch", "case", "type", "range", "break", "continue", "defer"}

// misspeltWord finds one of Go's words with a capital letter or with one slip in it, at the beginning of a line.
func misspeltWord(line string, lines []string) string {
	m := firstWord.FindStringSubmatch(line)
	if m == nil || slices.Contains(keywords, m[1]) || len(regexp.MustCompile(`\b`+m[1]+`\b`).FindAllString(strings.Join(lines, "\n"), 2)) > 1 {
		return "" // a word that comes more than once is a name of the learner's
	}
	first := m[1]
	for _, k := range keywords {
		if strings.EqualFold(k, first) {
			return "Go cares about capital letters: the word is " + k + "."
		}
	}
	for _, k := range keywords {
		if near(k, first) {
			return "Did you mean " + k + "?"
		}
	}
	return ""
}

// Names from other languages, or of a package, and what to write in Go.
var knownAs = map[string]string{
	"System": "Go prints with fmt.Println( ).", "console": "Go prints with fmt.Println( ).", "Console": "Go prints with fmt.Println( ).",
	"double": "Go's type for a number with decimals is float64.", "float": "Go's type for a number with decimals is float64.",
	"integer": "Go's type for a whole number is int.", "Integer": "Go's type for a whole number is int.", "number": "Go's type for a whole number is int.",
	"boolean": "Go's type for true and false is bool.", "Boolean": "Go's type for true and false is bool.",
	"str": "Go's type for a text is string.", "char": "Go's type for one character is rune.",
	"args":    "The words that the user typed are in os.Args. After flag.Parse() the ones that are not flags are flag.Arg(0), flag.Arg(1) and so on.",
	"wg":      "Nobody has made wg yet: var wg sync.WaitGroup, above the loop.",
	"mu":      "Nobody has made mu yet: var mu sync.Mutex, above the goroutines.",
	"sorted":  "Go has no sorted. slices.Sort( ) sorts the slice itself, so give it a copy.",
	"set":     "Go has no set. A map[string]bool does its work: the items are its keys.",
	"foreach": "Go's only loop word is for.",
	"open":    "Go opens a file with os.Open( ). It gives two things back, the file and an error.",
	"this":    "Go has no this. A method reaches its value by the name in the round brackets after func.",
	"self":    "Go has no self. A method reaches its value by the name in the round brackets after func.",
	"Pi":      "Pi is in the package math: math.Pi.", "PI": "Pi is in the package math: math.Pi.",
	"assert": noAssert, "assertEquals": noAssert, "expect": noAssert,
	"T": "The type is called testing.T.",
}

var (
	ofFmt  = regexp.MustCompile(`^(?:Println|Printf|Print|Sprintf|Sprint|Sprintln|Errorf)$`)
	ofMath = regexp.MustCompile(`(?i)^(?:round|abs|sqrt|pow|floor|ceil)$`)
	small  = []string{"int", "string", "float64", "bool", "error", "rune", "byte", "len", "append", "make", "nil", "true", "false", "panic"}
)

// nearName looks for the name that the learner may have meant: in Go itself, in the function around the line, and among
// the functions of the file.
func nearName(dir string, p problem, name string) string {
	switch pkg := packageName(dir, p); {
	case packages[name] != "":
		return "" // only its import is missing
	case name == pkg:
		return fmt.Sprintf("This file is in the package %s itself. Leave %s and the dot out.", pkg, pkg)
	case strings.HasSuffix(pkg, "_test") && strings.ToUpper(name[:1]) == name[:1]:
		return fmt.Sprintf("This file says package %s, so it sees nothing of the package %s. Write package %s at its top.", pkg, strings.TrimSuffix(pkg, "_test"), strings.TrimSuffix(pkg, "_test"))
	case knownAs[name] != "":
		return knownAs[name]
	case ofFmt.MatchString(name):
		return name + " belongs to the package fmt: write fmt." + name + "."
	case ofMath.MatchString(name):
		return fmt.Sprintf("That one is in the package math: math.%s, for a float64.", strings.ToUpper(name[:1])+strings.ToLower(name[1:]))
	case packages[strings.ToLower(name)] != "" && packages[name] == "":
		return "Go cares about capital letters: the package is called " + strings.ToLower(name) + "."
	}
	for _, s := range small {
		if s != name && strings.EqualFold(s, name) {
			return "Go cares about capital letters: it is " + s + "."
		}
	}
	if home := packageAbove(dir, p, name); home != "" {
		return fmt.Sprintf("%s is in the package %s: write %s.%s.", name, home, home, name)
	}
	if madeBelow(source(dir, p), p.line, name) {
		return name + " is made further down. A line knows only the names that are made above it."
	}
	names := namesAround(dir, p)
	for _, n := range names {
		if n != name && strings.EqualFold(n, name) {
			return fmt.Sprintf("Go cares about capital letters: there is %s, and no %s.", n, name)
		}
	}
	if regexp.MustCompile(`(?m)^func \([^)]*\) `+name+`\(`).MatchString(strings.Join(source(dir, p), "\n")) && !strings.HasPrefix(sourceLine(dir, p), "func") {
		return name + " is a method: its value comes before it, with a dot between them."
	}
	for _, n := range append(names, keywords...) {
		if near(n, name) {
			return fmt.Sprintf("Go does not know the name %s. Did you mean %s?", name, n)
		}
	}
	return ""
}

// packageAbove is the package one folder up, when that one has a function of this name. (summary uses the package expenses.)
func packageAbove(dir string, p problem, name string) string {
	here := filepath.Dir(path(dir, p))
	files, _ := filepath.Glob(filepath.Join(filepath.Dir(here), "*.go"))
	for _, file := range files {
		if pkg, ignored := kind(file); pkg != "main" && !ignored && filepath.Dir(here) != root {
			src, _ := os.ReadFile(file)
			if regexp.MustCompile(`(?m)^func ` + name + `\(`).Match(src) {
				return pkg
			}
		}
	}
	return ""
}

// madeBelow says whether the same function makes this variable only after the line.
func madeBelow(lines []string, line int, name string) bool {
	for _, l := range lines[min(line, len(lines)):] {
		if funcLine.MatchString(l) {
			return false
		}
		if regexp.MustCompile(`^(?:var\s+` + name + `\b|(?:\w+\s*,\s*)*` + name + `\s*(?:,\s*\w+\s*)*:=)`).MatchString(bare(l)) {
			return true
		}
	}
	return false
}

// namesAround are the names in the learner's function up to the line of the problem, and the functions and types of the file.
func namesAround(dir string, p problem) []string {
	var found, functions []string
	for i, line := range source(dir, p) {
		if m := regexp.MustCompile(`^(?:type|var|const) (\w+)`).FindStringSubmatch(line); m != nil {
			functions = append(functions, m[1])
		}
		if m := funcLine.FindStringSubmatch(line); m != nil {
			functions = append(functions, m[1])
			if i < p.line {
				head, _, _ := strings.Cut(line, "{")
				found = word.FindAllString(head, -1)
			}
		} else if i < p.line-1 {
			found = append(found, word.FindAllString(bare(line), -1)...)
		}
	}
	others, _ := filepath.Glob(filepath.Join(filepath.Dir(path(dir, p)), "*.go"))
	for _, other := range others { // the functions in the other files of the folder
		src, _ := os.ReadFile(other)
		for _, line := range strings.Split(string(src), "\n") {
			if m := funcLine.FindStringSubmatch(line); m != nil {
				functions = append(functions, m[1])
			}
		}
	}
	return append(found, functions...)
}

// plusBehind finds =+ in the file where a loop never ended.
func plusBehind(dir string, g goroutine) string {
	for _, line := range source(dir, problem{file: g.file}) {
		if equalsPlus.MatchString(bare(line)) {
			return " (There is a =+ in the file: it only puts the number in. += adds it.)"
		}
	}
	return ""
}

var equalsPlus = regexp.MustCompile(`[\w\])]\s*=\+\s*[\w(]`)

// near says whether one typing slip lies between two names: a letter wrong, missing or too many, or two of them swapped.
func near(a, b string) bool {
	if a == b || len(a) < 3 || len(b) < 3 {
		return false
	}
	short := min(len(a), len(b))
	i, j := 0, 0
	for i < short && a[i] == b[i] {
		i++
	}
	for j < short-i && a[len(a)-1-j] == b[len(b)-1-j] {
		j++
	}
	x, y := a[i:len(a)-j], b[i:len(b)-j]
	return len(x) <= 1 && len(y) <= 1 || len(x) == 2 && len(y) == 2 && x[0] == y[1] && x[1] == y[0]
}
