package main

import (
	"fmt"
	"os"
	"path/filepath"
	"regexp"
	"slices"
	"strconv"
	"strings"
)

// ---------- what the compiler says ----------

// A problem is one message of the compiler, or one remark of go vet.
type problem struct {
	file string // from the module's folder: 05-loops/loops.go
	line int
	text string
}

var problemLine = regexp.MustCompile(`^(?:\./)?([^\s:][^:]*\.go):(\d+)(?::\d+)?: (.*)$`)

// parse reads the messages in what go build or go vet printed. Lines that begin with a tab belong to the message above.
func parse(out string) []problem {
	var found []problem
	for _, line := range strings.Split(out, "\n") {
		if m := problemLine.FindStringSubmatch(line); m != nil {
			n, _ := strconv.Atoi(m[2])
			found = append(found, problem{strings.TrimPrefix(m[1], root+"/"), n, strings.TrimSpace(m[3])})
		} else if strings.HasPrefix(line, "\t") && len(found) > 0 {
			found[len(found)-1].text += ", " + strings.TrimSpace(line)
		}
	}
	return found
}

// The standard packages a beginner may use before importing them, by the name the code uses.
var packages = map[string]string{
	"atomic": "sync/atomic", "bufio": "bufio", "bytes": "bytes", "cmp": "cmp", "csv": "encoding/csv", "errors": "errors",
	"filepath": "path/filepath", "flag": "flag", "fmt": "fmt", "fs": "io/fs", "io": "io", "json": "encoding/json",
	"log": "log", "maps": "maps", "math": "math", "os": "os", "regexp": "regexp", "slices": "slices", "sort": "sort",
	"strconv": "strconv", "strings": "strings", "sync": "sync", "testing": "testing", "time": "time", "unicode": "unicode",
	"utf8": "unicode/utf8",
}

const goMeaning = "go only starts a call, and nothing comes back from it. Store the result inside the goroutine: go func() { ... }()."

// What the most common messages of the compiler ask for, in plain words. The message itself is always quoted too.
var meanings = []struct {
	message *regexp.Regexp
	meaning string
}{
	{regexp.MustCompile(`^declared and not used: (\w+)`), "You made $1, but no line uses it. Use it, or delete the line that makes it."},
	{regexp.MustCompile(`^"([^"]+)" imported and not used`), "Nothing in this file uses the package $1. Delete it from the imports."},
	{regexp.MustCompile(`^undefined: (\w+)\.(\w+)`), "The package $1 has nothing with the name $2. Look at the spelling and at the capital letters."},
	{regexp.MustCompile(`^(\w+)\.(?i:join) undefined \(type \[\]string`), "Join is a function of the package strings. The slice goes into its brackets, and then what goes between the words: strings.Join($1, ...)."},
	{regexp.MustCompile(`^(\S+)\.(?i:length|size|len) undefined \(type (?:string|\[\]\w+) has no field or method`), "Go has a function for that: len($1)."},
	{regexp.MustCompile(`^([\w.]+)\.(?i:count) undefined \(type \[\]\w+ has no field or method`), "Go has a function for that: len($1)."},
	{regexp.MustCompile(`^([\w.]+)\.(?i:append|push|add) undefined \(type \[\]\w+ has no field or method`), "append is a function that gives the longer slice back: $1 = append($1, ...)."},
	{regexp.MustCompile(`^\S+\.(?i:equals) undefined \(type string has no field or method`), "Go compares two texts with ==."},
	{regexp.MustCompile(`^\S+ undefined \(type string has no field or method`), "A text has no methods in Go. Its tools are functions of the package strings."},
	{regexp.MustCompile(`^(?:undefined: sum$|\w+\.(?i:sum) undefined \(type \[\]\w+ has no field or method)`), "Go has no function for a sum. Walk through the slice with a loop, and add up."},
	{regexp.MustCompile(`cannot use "(true|false)" \(untyped string constant\) as bool value`), "$1 is not a text: write it without quotes."},
	{regexp.MustCompile(`cannot use .* as bool value in return statement`), "This function answers true or false. A comparison gives such an answer."},
	{regexp.MustCompile(`of type (\w+)\) as (\w+) value in return statement$`), "The first line of the function promises the type $2, and this has the type $1."},
	{regexp.MustCompile(`^undefined: (?:True|False)$`), "Go writes true and false with a small letter at the start."},
	{regexp.MustCompile(`^undefined: (?:None|null|NULL)$`), "The word for nothing is nil in Go."},
	{regexp.MustCompile(`^undefined: (\w+)`), "Go does not know the name $1 on that line. Look at the spelling. A name made inside { } is only known inside them."},
	{regexp.MustCompile(`^missing return`), "The function promises a value, but one way through it ends without a return."},
	{regexp.MustCompile(`^method (\w+)\.(\w+) already declared at`), "$1 has its method $2 already. The receiver, in the brackets after func, says which type a method belongs to."},
	{regexp.MustCompile(`redeclared in this block|already declared at`), "Two things have the same name. Keep one of them. (A copy of the file in the same folder counts too.)"},
	{regexp.MustCompile(`^no new variables on left side of :=`), "That name exists already, so write = instead of :=."},
	{regexp.MustCompile(`^(?:cannot use |invalid argument: )?(\S+) \((?:value|variable) of type func\(`), "$1 is the function itself. To get its answer, call it: write round brackets after the name, with what it needs between them."},
	{regexp.MustCompile(`mismatched types .*\bfunc\(`), "One side is a function that nobody has called. Write round brackets after its name, with what it needs between them: ()."},
	{regexp.MustCompile(`mismatched types (byte|rune) and untyped string|cannot convert "." \(untyped string constant\) to type (byte|rune)`), "One character is written in single quotes, like 'a'. Double quotes make a string."},
	{regexp.MustCompile(`mismatched types untyped bool and`), "Go compares only two values at a time. Write two whole questions and join them: && is and, || is or. A range is n >= 1 && n <= 5."},
	{regexp.MustCompile(`mismatched types .*\*\w+`), "One side is a pointer, an address. With * in front of its name you get the value that lies there."},
	{regexp.MustCompile(`(\w+) \(variable of type \*\w+\) (?:cannot be ordered|must be integer|as (?:int|string|bool|float64) value)`), "$1 is a pointer, an address. *$1 is the value that lies there."},
	{regexp.MustCompile(`has no field or method \w+, but does have (?:field|method) (\w+)`), "Go cares about capital letters: it is called $1."},
	{regexp.MustCompile(`^\S+\.(?i:sort) undefined \(type \[\]`), "Go sorts with a function: sort.Strings( ) for texts, slices.Sort( ) for any slice."},
	{regexp.MustCompile(`undefined \(type map\[`), "A map has no methods in Go: m[key] = value puts something in, m[key] reads it, and for key := range m walks through the keys."},
	{regexp.MustCompile(`cannot range over .+ \(value of type bool\)`), "That is only true or false, so there is nothing to walk through. A for takes such a question alone, without range."},
	{regexp.MustCompile(`^append\((\S+), .*is not used$`), "append gives the longer slice back, and nobody keeps it here: $1 = append($1, ...)."},
	{regexp.MustCompile(`\(value of type int\) as float64 value|mismatched types float64 and int\)`), "An int does not become a float64 by itself: write float64( ) around it. (Around each number, before a division: two ints divide without a fraction.)"},
	{regexp.MustCompile(`cannot use nil as ([A-Z]\w*) value`), "A struct is always there, it is never nil. An empty one is $1{}."},
	{regexp.MustCompile(`^invalid argument: .* \((?:variable|value) of type (?:map|\[\]).*cannot be ordered`), "max and min compare single values. Walk through the others with a loop, and keep the biggest that you have seen."},
	{regexp.MustCompile(`of type (\w+)\) as (\w+) value in assignment$`), "The variable on the left has the type $2, and this has the type $1."},
	{regexp.MustCompile(`^use of package (\w+) without selector`), "$1 is a package. After it come a dot and the name of one of its functions."},
	{regexp.MustCompile(`^(\w+)\.\w+ undefined \(type \[\]\S+ has no field or method`), "$1 is the whole slice. Walk through it with a loop, and ask each item."},
	{regexp.MustCompile(`^([\w.]+) \(type\) is not an expression`), "$1 is the name of a type. A value belongs here, by the name of its variable."},
	{regexp.MustCompile(`mismatched types \w+ and \[\]\w+|mismatched types \[\]\w+ and`), "One side is a whole slice. Take one item after the other, with a loop."},
	{regexp.MustCompile(`cannot use (\S+) \(value of type \[\]\S+\) as int value`), "That is a whole slice. len( ) says how many items it has."},
	{regexp.MustCompile(`cannot use (\S+)\[[^\]:]+\] \(variable of type \S+\) as \[\]\S+ value`), "That is one single item, and a whole slice belongs here. $1[:n] is the part from the start up to n."},
	{regexp.MustCompile(`cannot use \S+ \(variable of type (?:int|string|float64|bool)\) as (map|\[\])\S+ value`), "That is one single value, and something that holds many of them belongs here."},
	{regexp.MustCompile(`cannot use \S+ \(variable of type map\S+\) as \[\]\S+ value`), "That is the whole map, and a slice belongs here. Collect the items in a slice of their own while the loop runs."},
	{regexp.MustCompile(`cannot use \S+ \(variable of type map\S+\) as map\S+ value`), "One map is not the other: compare the type of the keys, in the brackets, and the type of the values after them."},
	{regexp.MustCompile(`as rune value`), "One of the two is a whole text, and the other one a single rune: strings.ToUpper( ) is for texts, unicode.ToUpper( ) for one rune."},
	{regexp.MustCompile(`^cannot assign to \w+\[[^\]]+\] \(neither addressable`), "A text cannot be changed in place. Make a []rune of it, change that one, and turn it back with string( )."},
	{regexp.MustCompile(`^invalid array length`), "The length of an array is fixed before the program runs. A slice can have any length: make([]int, n)."},
	{regexp.MustCompile(`^(?:map|\[\])\S* \(type\) is not an expression`), "That is only the name of the type. With {} after it you get an empty one."},
	{regexp.MustCompile(`^invalid append: argument must be a slice`), "append is for slices. In a map you store with a key: m[key] = value."},
	{regexp.MustCompile(`cannot convert .+ \(untyped bool value\) to type`), "There is a value after the word switch, so every case wants such a value. For questions like x >= 80, switch stands alone: switch {"},
	{regexp.MustCompile(`index \w+ \(variable of type string\) must be integer`), "Only a map can be asked with a text. A slice has the positions 0, 1, 2: make a map, like map[string]bool{}."},
	{regexp.MustCompile(`\(untyped string constant\) as (?:float64|bool) value`), "That is a text, because it is in quotes, and something else belongs there."},
	{regexp.MustCompile(`cannot use (\S+) \(variable of type \[\]\S+\) as (?:int|string|float64|bool) value`), "$1 is the whole slice, and one single value belongs here."},
	{regexp.MustCompile(`cannot convert \S+ \(variable of type string\) to type (?:int|float64)`), "strconv.Atoi reads a whole number out of a text, and strconv.ParseFloat one with decimals."},
	{regexp.MustCompile(`\(untyped string constant\) to type error$`), "errors.New makes an error out of a text."},
	{regexp.MustCompile(`cannot use (\S+) \(variable of struct type (\w+)\) as`), "$1 is the whole $2. What is asked for is one of its fields: write $1, a dot, and the name of the field."},
	{regexp.MustCompile(`mismatched types [A-Z]\w* and untyped nil`), "A struct is always there, so it is never nil. Ask one of its fields."},
	{regexp.MustCompile(`arguments in conversion to ([A-Z]\w*)`), "A struct is made with braces, not with round brackets: $1{ ... }."},
	{regexp.MustCompile(`^unknown field \w+ in struct literal of type \w+, but does have (\w+)`), "Go cares about capital letters: it is called $1."},
	{regexp.MustCompile(`\(value of type string\) as \[\]byte value`), "The function promises []byte. What json.Marshal gives is that already, so give it back as it is."},
	{regexp.MustCompile(`^too many arguments in call to errors\.New`), "errors.New takes one finished text. With verbs like %d and %w it is fmt.Errorf."},
	{regexp.MustCompile(`mismatched types string and untyped nil`), "A text is always there, so it is never nil. An empty one is \"\"."},
	{regexp.MustCompile(`mismatched types (?:float64|int) and ([A-Z]\w*)\)`), "$1 is not a number. Ask the value for the number that you need."},
	{regexp.MustCompile(`cannot call (\S+) \(variable of type (?:int|float64|string|bool)\)`), "$1 is a value, not a function: leave the round brackets out."},
	{regexp.MustCompile(`cannot index (\w+) \(variable of type \*?[A-Z]\w*\)`), "Square brackets are for slices and maps. What a struct holds comes after a dot."},
	{regexp.MustCompile(`^too many return values, have \(.*\), want \(\)`), "The first line of this function names no type for a result. Either it gets one, after the round brackets, or nothing comes after return."},
	{regexp.MustCompile(`cannot call (\w+) \(variable of type \[\]\w+\)`), "$1 is a slice. The position goes in square brackets: $1[0]."},
	{regexp.MustCompile(`to type interface\{Error\(\) string\}|operator ! not defined on \w+ \(variable of interface type error\)`), "An error is not a text, and it is not true or false either. Ask whether it is nil: err == nil says that all went well."},
	{regexp.MustCompile(`invalid argument: index (\w+) \(variable of type .+\) must be integer`), "$1 is the item itself and not its position. Leave the slice and the square brackets out."},
	{regexp.MustCompile(`cannot use nil as (?:int|float64|string|bool) value`), "nil is for things that can be missing, like an error. A number, a text, and true or false are always there."},
	{regexp.MustCompile(`mismatched types int and float64`), "A whole number has no room for decimals. If it is a total, let it start as a float64: 0.0 and not 0. If not, convert it with float64( )."},
	{regexp.MustCompile(`mismatched types untyped rune and string|mismatched types string and untyped rune`), "Single quotes make a rune, and that is a number. A text goes in double quotes, also when it is one sign long."},
	{regexp.MustCompile(`mismatched types untyped string and int|mismatched types int and untyped string`), "+ joins only text with text. fmt.Sprintf puts numbers into a text."},
	{regexp.MustCompile(`mismatched types (?:string and (?:untyped )?int|(?:untyped )?int and string)`), "One side is a text, and the other one a number. (A number in quotes is a text too.)"},
	{regexp.MustCompile(`mismatched types`), "Both sides must have the same type. Convert one of them."},
	{regexp.MustCompile(`operator [&|] not defined on .*bool`), "Between two questions, and is && and or is ||, each with two signs."},
	{regexp.MustCompile(`operator ! not defined on`), "! needs something after it that is true or false. Put the whole comparison in brackets, !(n%3 == 0), or ask the opposite, n%3 != 0."},
	{regexp.MustCompile(`^non-boolean condition`), "An if needs something that is true or false, like count > 0."},
	{regexp.MustCompile(`^assignment mismatch`), "There must be one name on the left for every value on the right. Write _ for one that you do not need."},
	{regexp.MustCompile(`cannot use "[^"]*" \(untyped string constant\) as int value in struct literal`), "A text stands where a whole number belongs. Take the quotes away, or put the values into the order of the fields."},
	{regexp.MustCompile(`cannot use "[^"]*" \(untyped string constant\) as int value`), "That is a text, because it stands in quotes, and a whole number belongs there."},
	{regexp.MustCompile(`cannot use \S+ \(untyped int constant\) as string value`), "That is a number, and a text belongs there: put it in double quotes."},
	{regexp.MustCompile(`^(not enough|too many) return values`), "The first line of the function says how many values it gives back, and of which type."},
	{regexp.MustCompile(`string (literal )?not terminated|newline in string`), "A text starts and ends with a double quote, on one line."},
	{regexp.MustCompile(`more than one character in rune literal`), "Text goes in double quotes. Single quotes hold one single character."},
	{regexp.MustCompile(`untyped rune constant \d+\) as string value`), "Text goes in double quotes, also when it is only one letter."},
	{regexp.MustCompile(`\(no value\) used as value`), "This function gives nothing back, so its call goes on a line of its own. (slices.Sort changes the very slice that you hand it.)"},
	{regexp.MustCompile(`string does not implement error`), "A text is not an error yet. errors.New makes one out of a plain text, fmt.Errorf out of a text with verbs."},
	{regexp.MustCompile(`^multiple-value .* in single-value context`), "This call gives back more than one value. Catch them all first, or give them back as they are, with nothing beside the call."},
	{regexp.MustCompile(`^expression in (go|defer) must be function call`), "The word $1 needs a call, with round brackets at the end. A function without a name gets them after its last brace: }()."},
	{regexp.MustCompile(`^syntax error: cannot use .*(=|assignment).* as value`), "One = puts a value into a variable. To ask whether two things are equal, write ==."},
	{regexp.MustCompile(`^missing ',' before newline`), "In a list that goes over several lines, every line ends with a comma, the last one too."},
	{regexp.MustCompile(`^invalid character U\+201[89CDcd]`), "These are the curly quotes of a document or a web page. Go wants the straight ones: type them on your keyboard."},
	{regexp.MustCompile(`^missing import path`), "The name of a package goes in double quotes: import \"fmt\"."},
	{regexp.MustCompile(`^expected 'package', found 'EOF'`), "The file is empty. Every Go file begins with a package line."},
	{regexp.MustCompile(`^syntax error: imports must appear before other declarations`), "import goes at the top, between the package line and the first func."},
	{regexp.MustCompile(`^syntax error: unexpected EOF, expected }`), "The file ends, and a { is still open: a } is missing."},
	{regexp.MustCompile(`^syntax error: unexpected semicolon or newline before {`), "The { goes at the end of the line before, not on a line of its own."},
	{regexp.MustCompile(`^syntax error: unexpected comma after top level declaration`), "Two result types go in round brackets: (int, int)."},
	{regexp.MustCompile(`^syntax error: unexpected \* in parameter list`), "In Go the star goes in front of the type's name, not after it."},
	{regexp.MustCompile(`^syntax error: unexpected & in parameter list`), "& takes the address of a value. The type of an address is written with a star in front of the type's name."},
	{regexp.MustCompile(`^too many arguments in call to math.Round`), "math.Round takes one number and gives a whole one. To keep decimals, multiply before it, and divide after it."},
	{regexp.MustCompile(`^(?:too many|not enough) arguments in call to (\S+),`), "Compare the values in the brackets with the first line of $1: as many of them, and in the same order."},
	{regexp.MustCompile(`cannot indirect \d+ \(untyped`), "Go has no sign for \"to the power of\". Multiply: x * x, or use math.Pow(x, 2)."},
	{regexp.MustCompile(`operator \^ not defined on`), "^ does not mean \"to the power of\" in Go. Multiply: x * x, or use math.Pow(x, 2)."},
	{regexp.MustCompile(`^cannot assign to &(\w+)`), "&$1 is the address of $1 itself, and that cannot change. *$1 is the value that lies at the address in $1."},
	{regexp.MustCompile(`^non-name \*(\w+) on left side of :=`), "*$1 is there already, so write = and not :=."},
	{regexp.MustCompile(`cannot indirect (\S+) \(variable of (?:struct )?type (\w+)\)`), "A star follows an address, and $1 is not an address: it is a plain $2."},
	{regexp.MustCompile(`^operand for field selector (\w+) must be value of type (\w+)`), "$2 is the name of a type, not of a value. $1 belongs to one single value: write the name of its variable in front, or in a method the name of the receiver."},
	{regexp.MustCompile(`^syntax error: unexpected keyword else`), "else goes on the same line as the closing brace before it: } else {."},
	{regexp.MustCompile(`^syntax error: unexpected name (?:and|or)\b`), "Go has signs for these words: && means and, || means or, ! means not."},
	{regexp.MustCompile(`^syntax error: unexpected name elif\b`), "Go has no elif. Write else if."},
	{regexp.MustCompile(`^syntax error: unexpected name (?:in|not)\b`), "Go has no word in. A loop over a list is for _, x := range list, and slices.Contains(list, x) asks whether x is in it."},
	{regexp.MustCompile(`^syntax error: unexpected (?:[<>]=?|[=!]=), expected expression`), "Each side of && and || is a whole question, with something on both sides: n >= 1 && n <= 5."},
	{regexp.MustCompile(`^syntax error: unexpected keyword go, expected expression`), goMeaning},
	{regexp.MustCompile(`^syntax error`), "Something is missing or too much there, or at the end of the line before: a bracket, a brace, a quote or a comma."},
	{regexp.MustCompile(`^no required module provides package`), "Check has only Go's own standard library. This task needs nothing else."},
	{regexp.MustCompile(`^package (\S+) is not in std`), "Go has no package with that name. Look at the spelling in the imports."},
	{regexp.MustCompile(`is not used$`), "That line works out a value and then drops it. Give it back, or keep it in a variable."},
}

// What other languages write behind the dot of a text, in small letters, and what Go has in its place.
var onText = map[string]string{
	"tolower": "strings.ToLower(%s)", "tolowercase": "strings.ToLower(%s)", "lower": "strings.ToLower(%s)", "lowercase": "strings.ToLower(%s)",
	"toupper": "strings.ToUpper(%s)", "touppercase": "strings.ToUpper(%s)", "upper": "strings.ToUpper(%s)", "uppercase": "strings.ToUpper(%s)",
	"contains": "strings.Contains(%s, ...)", "includes": "strings.Contains(%s, ...)", "count": "strings.Count(%s, ...)",
	"split": "strings.Split(%s, ...)", "replace": "strings.ReplaceAll(%s, ..., ...)", "replaceall": "strings.ReplaceAll(%s, ..., ...)",
	"trim": "strings.TrimSpace(%s)", "strip": "strings.TrimSpace(%s)", "trimspace": "strings.TrimSpace(%s)",
	"startswith": "strings.HasPrefix(%s, ...)", "hasprefix": "strings.HasPrefix(%s, ...)", "endswith": "strings.HasSuffix(%s, ...)",
	"hassuffix": "strings.HasSuffix(%s, ...)", "indexof": "strings.Index(%s, ...)", "index": "strings.Index(%s, ...)", "find": "strings.Index(%s, ...)",
	"charat": "%s[i]",
}

// The names of a few packages that beginners write often, to find the one that was meant.
var exported = map[string][]string{
	"fmt":     {"Println", "Printf", "Print", "Sprintf", "Sprint", "Errorf", "Fprintln"},
	"math":    {"Round", "Floor", "Ceil", "Abs", "Sqrt", "Pow", "Max", "Min", "Pi"},
	"strconv": {"Atoi", "Itoa", "ParseFloat", "ParseInt", "FormatInt", "Quote"},
	"errors":  {"New", "Is", "As", "Join"},
	"strings": {"ToLower", "ToUpper", "Contains", "ContainsRune", "Fields", "Split", "SplitN", "Join", "TrimSpace", "Trim", "HasPrefix", "HasSuffix", "Index", "IndexRune", "Replace", "ReplaceAll", "Repeat", "Count", "Cut", "Title"},
	"unicode": {"ToLower", "ToUpper", "IsLetter", "IsDigit", "IsUpper", "IsLower", "IsSpace"},
	"sort":    {"Strings", "Ints", "Slice"},
	"os":      {"Open", "ReadFile", "Create", "Args", "Exit", "Stdin", "Stdout", "Stderr"},
	"bufio":   {"NewScanner", "NewReader"},
	"json":    {"Marshal", "Unmarshal", "MarshalIndent", "NewDecoder", "NewEncoder"},
	"csv":     {"NewReader", "NewWriter"},
	"flag":    {"Int", "String", "Bool", "Parse", "Arg", "Args"},
	"io":      {"EOF", "ReadAll"},
	"sync":    {"WaitGroup", "Mutex", "RWMutex", "Once"},
	"slices":  {"Sort", "SortFunc", "Contains", "Reverse", "Max", "Min", "Index"},
}

var (
	inPackage  = regexp.MustCompile(`^undefined: (\w+)\.(\w+)`)
	textMethod = regexp.MustCompile(`^([\w.\[\]]+)\.(\w+) undefined \(type string has no field or method`)
)

func meaning(text string) string {
	if m := inPackage.FindStringSubmatch(text); m != nil {
		if len(exported[m[1]]) > 0 && !slices.Contains(exported[m[1]], m[2]) {
			for _, other := range []string{"fmt", "strings", "strconv", "math", "errors", "unicode", "os", "slices"} {
				if other != m[1] && slices.Contains(exported[other], m[2]) {
					return fmt.Sprintf("The package %s has no %s. It is in %s: write %s.%s.", m[1], m[2], other, other, m[2])
				}
			}
		}
		if known, _, _ := strings.Cut(onText[strings.ToLower(m[2])], "("); m[1] == "strings" && strings.HasPrefix(known, "strings.") && known != "strings."+m[2] {
			return "Go calls it " + known + "."
		}
		for _, name := range exported[m[1]] {
			if near(name, m[2]) || strings.EqualFold(name, m[2]) {
				return fmt.Sprintf("The package %s has nothing with the name %s. Did you mean %s.%s?", m[1], m[2], m[1], name)
			}
		}
	}
	if m := textMethod.FindStringSubmatch(text); m != nil && onText[strings.ToLower(m[2])] != "" {
		return "A text has no methods in Go. For this one you write " + fmt.Sprintf(onText[strings.ToLower(m[2])], m[1]) + "."
	}
	if m := regexp.MustCompile(`^undefined: (\w+)$`).FindStringSubmatch(text); m != nil && packages[m[1]] != "" {
		return fmt.Sprintf("%s is a package. Add %q to the imports at the top of the file.", m[1], packages[m[1]])
	}
	if m := regexp.MustCompile(`^package (\w+) is not in std`).FindStringSubmatch(text); m != nil && strings.Contains(packages[m[1]], "/") {
		return fmt.Sprintf("The import needs the whole path of a package: %q.", packages[m[1]])
	}
	for _, m := range meanings {
		if at := m.message.FindStringSubmatchIndex(text); at != nil {
			return string(m.message.ExpandString(nil, m.meaning, text, at))
		}
	}
	return ""
}

var goPath = regexp.MustCompile(` \(/opt/go/[^)]*\)`)

// explainCompile turns what the compiler said about the learner's code into a message. Only here does code "not compile".
func explainCompile(dir, out string) string {
	problems := parse(out)
	if strings.Contains(out, "function main is undeclared") {
		return "your program has no func main() yet, with a small m. Go starts every program there."
	}
	if len(problems) == 0 {
		return "Go could not compile your code. It said: " + firstLine(out)
	}
	p := mainProblem(problems)
	text, _, _ := strings.Cut(goPath.ReplaceAllString(p.text, ""), "; to add it:")
	text = strings.TrimSuffix(strings.ReplaceAll(text, dir+"/", ""), ".")
	message := fmt.Sprintf("%s does not compile yet. Line %d: %s.", short(dir, p.file), p.line, text)
	slip := habit(dir, p, text)
	switch {
	case slip != "":
		message += " " + slip
	case strings.HasPrefix(sourceLine(dir, p), "while"):
		message += " Go has no while. Its only loop word is for."
	case strings.HasSuffix(text, "outside function body") && slipInLine(sourceLine(dir, p), text) != "":
		message += " " + slipInLine(sourceLine(dir, p), text)
	case strings.HasSuffix(text, "outside function body"), strings.HasPrefix(text, "expected declaration, found "): // go build, go test
		message += " This line is outside every function, and Go runs lines only inside one. Move it into " + tryPlace(dir, p) +
			", or delete it. (Or a } above it closes its function too early.)"
	default:
		if m := rangeOne(dir, p); m != "" {
			message += " " + m
		} else if m := lineMeaning(dir, p, text); m != "" {
			message += " " + m
		} else if m := meaning(text); m != "" {
			message += " " + m
		}
		if name := enclosing(dir, p); name == "init" || name == "main" && packageName(dir, p) != "main" {
			message += " If that line is only left from trying things out, delete it."
		}
	}
	if more := len(problems) - 1; more == 1 {
		message += " There is one more message in Output."
	} else if more > 1 {
		message += fmt.Sprintf(" There are %d more messages in Output.", more)
	}
	return message
}

// mainProblem is the first problem that is more than a name left over: a name is often left over because of the other one.
func mainProblem(problems []problem) problem {
	for _, p := range problems {
		if !leftOver.MatchString(p.text) {
			return p
		}
	}
	return problems[0]
}

var (
	leftOver      = regexp.MustCompile(`imported (?:as \w+ )?and not used|^declared and not used`)
	undefinedName = regexp.MustCompile(`^undefined: (\w+)$`)
	unusedName    = regexp.MustCompile(`^declared and not used: (\w+)$`)
	inTag         = regexp.MustCompile(`rune literal|in struct type`)
	assignment    = regexp.MustCompile(`^([\w\s,]*[\w\s])=[^=]`)
	severalNames  = regexp.MustCompile(`\w\s*,\s*\w+[\w\s,]*:=`)
)

// lineMeaning explains a message for which one has to look at the learner's line too. "" when it has nothing to add.
func lineMeaning(dir string, p problem, text string) string {
	line := sourceLine(dir, p)
	if m := slipInLine(line, text); m != "" {
		return m
	}
	switch {
	case strings.Contains(line, "json:") && !strings.Contains(line, "`") && inTag.MatchString(text):
		return "A tag goes between backticks (`). On most keyboards this key is at the top left."
	case strings.HasPrefix(text, "syntax error: unexpected = at end of statement") && strings.HasPrefix(line, "return "):
		return "One = puts a value into a variable. To ask whether two things are equal, write ==."
	case strings.HasPrefix(text, "syntax error: unexpected = at end of statement") && strings.HasPrefix(line, "go "):
		return goMeaning
	case strings.HasPrefix(text, "too many return values") && strings.HasPrefix(line, "return fmt.Print"):
		return "fmt.Printf prints a text. fmt.Sprintf gives the finished text back."
	}
	if m := undefinedName.FindStringSubmatch(text); m != nil {
		if packages[m[1]] == "" && isField(source(dir, p), m[1]) {
			return fmt.Sprintf("%s is a field, so it belongs to one value. In a method that value is the receiver: write its name and a dot in front, like r.%s.", m[1], m[1])
		}
		if left := assignment.FindStringSubmatch(line); left != nil && hasWord(left[1], m[1]) {
			return fmt.Sprintf("Nobody has made %s yet. A new variable needs := the first time. A plain = only changes one that is there.", m[1])
		}
	}
	if m := unusedName.FindStringSubmatch(text); m != nil && madeAbove(dir, p, m[1]) {
		return fmt.Sprintf("There are two variables called %s now, because := makes a new one. To change the one further up, write = instead.", m[1])
	} else if m != nil && m[1] == "err" {
		return "You catch the error, but no line looks at it. Ask if err != nil before you go on."
	} else if m != nil && severalNames.MatchString(line) {
		if m[1] == "err" {
			return "You catch the error, but no line looks at it. Ask if err != nil before you use the other value."
		}
		return fmt.Sprintf("You made %s, but no line uses it. Use it, or write _ in its place.", m[1])
	}
	return ""
}

var (
	forBrackets = regexp.MustCompile(`^for\s*\(`)
	forCommas   = regexp.MustCompile(`^for\s+\w+\s*:=\s*[^,;{]+,[^;]*\{$`)
	printNoText = regexp.MustCompile(`fmt\.Print(?:ln|f)?\([^"` + "`" + `']*$`)
	aFunction   = regexp.MustCompile(`^\w+\([^()]*\)[^=]*\{$`)
	bareName    = regexp.MustCompile(`^func\s+(?:\([^)]*\)\s*)?\w+\((?:[^)]*,\s*)?(\w+)\)`)
	manyTexts   = regexp.MustCompile(`^too many return values, have \(string(?:, string)+\), want \(string\)`)
)

// slipInLine knows what beginners write when the compiler's words lead somewhere else. "" when the line is none of these.
func slipInLine(line, text string) string {
	isSyntax := strings.HasPrefix(text, "syntax error")
	switch m := bareName.FindStringSubmatch(line); {
	case isSyntax && forBrackets.MatchString(line):
		return "Go has no round brackets around the parts of a for. It looks like this: for i := 0; i < 3; i++ {"
	case isSyntax && forCommas.MatchString(line) && !strings.Contains(line, "range"):
		return "The three parts of a for are kept apart by semicolons, not by commas."
	case isSyntax && printNoText.MatchString(line) && strings.Contains(line, " "):
		return "A text goes in double quotes, from its first letter to its last sign."
	case strings.HasSuffix(text, "outside function body") && aFunction.MatchString(line):
		return "A function begins with the word func, in front of its name."
	case m != nil && text == "undefined: "+m[1]:
		return fmt.Sprintf("Every parameter needs its type after its name, like %s int.", m[1])
	case manyTexts.MatchString(text):
		return "Go puts pieces of text together with +. A comma makes several results out of them."
	case strings.Contains(text, "mismatched types") && strings.Contains(text, "string") && strings.Contains(line, "fmt.Println(") && strings.Contains(line, "+"):
		return "+ joins only text with text. In fmt.Println you can write a comma in its place."
	}
	return ""
}

// isField says whether a struct type of the file has a field of that name.
func isField(lines []string, name string) bool {
	return regexp.MustCompile(`\bstruct\s*\{[^}]*\b` + name + `\b[^}]*\}`).MatchString(regexp.MustCompile("`[^`]*`").ReplaceAllString(strings.Join(lines, "\n"), "")) // without the tags
}

func hasWord(text, word string) bool {
	return regexp.MustCompile(`\b` + word + `\b`).MatchString(text)
}

// madeAbove says whether the variable that a line makes with := hides one of the same name further out: one that a line
// above makes, further to the left in the same function, or one of the function's parameters.
func madeAbove(dir string, p problem, name string) bool {
	lines := source(dir, p)
	if p.line > len(lines) || !strings.Contains(lines[p.line-1], ":=") {
		return false
	}
	indent := func(line string) int { return len(line) - len(strings.TrimLeft(line, " \t")) }
	made := regexp.MustCompile(`\b` + name + `\b[\w\s,]*:=|^\s*var\s[\w\s,]*\b` + name + `\b`)
	for i := p.line - 2; i >= 0; i-- {
		if funcLine.MatchString(lines[i]) {
			return regexp.MustCompile(`[(,]\s*` + name + `\b`).MatchString(lines[i])
		}
		if indent(lines[i]) < indent(lines[p.line-1]) && made.MatchString(lines[i]) {
			return true
		}
	}
	return false
}

var rangeLine = regexp.MustCompile(`^\s*for\s+(\w+)\s*:=\s*range\s+(.+?)\s*\{`)

// rangeOne explains an int that nobody expected: in "for s := range shapes" the one name is the position, not the item.
func rangeOne(dir string, p problem) string {
	lines := source(dir, p)
	if !regexp.MustCompile(`\bint\b`).MatchString(p.text) || p.line > len(lines) {
		return ""
	}
	for i := p.line - 1; i >= 0 && !funcLine.MatchString(lines[i]); i-- {
		m := rangeLine.FindStringSubmatch(lines[i])
		if m == nil || !regexp.MustCompile(`\b`+m[1]+`\b`).MatchString(p.text) {
			continue
		}
		if counts(lines[:i], m[2]) {
			return ""
		}
		if strings.Contains(p.text, "types string and int") || strings.Contains(p.text, "types int and string") { // a map, or a text in it
			return fmt.Sprintf("With only one name, range over a map gives its keys, and %s is one of them. Write two names: for key, %s := range %s.", m[1], m[1], m[2])
		}
		return fmt.Sprintf("With only one name, range gives the positions 0, 1, 2 and so on, and not the items. Write two names: for _, %s := range %s.", m[1], m[2])
	}
	return ""
}

// counts says whether "for i := range what" counts up to a number. Then the one name is an int on purpose. above are the
// lines above the loop.
func counts(above []string, what string) bool {
	if regexp.MustCompile(`^\d+$|^len\(`).MatchString(what) {
		return true
	}
	for i := len(above) - 1; i >= 0; i-- {
		if funcLine.MatchString(above[i]) {
			return regexp.MustCompile(`\b` + regexp.QuoteMeta(what) + `(?:\s*,\s*\w+)*\s+int\b`).MatchString(above[i])
		}
	}
	return false
}

// tryPlace says where a line belongs that only tries a function out.
func tryPlace(dir string, p problem) string {
	pkg := packageName(dir, p)
	if strings.HasSuffix(p.file, "_test.go") || pkg == "eta" { // chapter 17 has tests, and no program
		return "a test"
	}
	for _, program := range []string{"run.go", "ask.go"} { // chapter 6 calls it ask.go
		if _, ignored := kind(filepath.Join(workspace, dir, program)); ignored && pkg != "main" {
			return "main of " + program
		}
	}
	return "main"
}

// path is where the file of a problem is. go build names a file from the module's folder, or from the chapter's own.
func path(dir string, p problem) string {
	for _, module := range []string{root, filepath.Join(root, dir), filepath.Join(root, "eta")} { // chapter 17 has a module of its own
		if full := filepath.Join(module, p.file); exists(full) {
			return full
		}
	}
	return filepath.Join(root, dir, p.file)
}

func exists(path string) bool {
	_, err := os.Stat(path)
	return err == nil
}

// packageName is the package that the file of a problem belongs to.
func packageName(dir string, p problem) string {
	pkg, _ := kind(path(dir, p))
	return pkg
}

// source gives the lines of the learner's file that a problem is about.
func source(dir string, p problem) []string {
	src, _ := os.ReadFile(path(dir, p))
	return strings.Split(string(src), "\n")
}

// sourceLine is the learner's line that a problem is about.
func sourceLine(dir string, p problem) string {
	if lines := source(dir, p); p.line >= 1 && p.line <= len(lines) {
		return strings.TrimSpace(lines[p.line-1])
	}
	return ""
}

// around gives the lines of the function that a problem's line stands in, from its func to its last brace.
func around(dir string, p problem) []string {
	lines := source(dir, p)
	start := min(max(p.line-1, 0), len(lines)-1)
	for start > 0 && !strings.HasPrefix(lines[start], "func ") {
		start--
	}
	end := start + 1
	for end < len(lines) && !strings.HasPrefix(lines[end], "}") {
		end++
	}
	return lines[start:end]
}

// enclosing is the name of the function that a problem's line stands in, or the last one above it. "" when there is none.
func enclosing(dir string, p problem) string {
	name := ""
	for i, line := range source(dir, p) {
		if i >= p.line {
			break
		}
		if m := funcLine.FindStringSubmatch(line); m != nil {
			name = m[1]
		}
	}
	return name
}

// explainNames is for code that compiles, while Check cannot call the function: another name or other types.
func explainNames(c chapter, t task, out string) string {
	text := firstLine(out)
	if problems := parse(out); len(problems) > 0 {
		text = problems[0].text
	}
	if m := regexp.MustCompile(`(\w+) does not implement .*method (\w+) has pointer receiver`).FindStringSubmatch(text); m != nil {
		return fmt.Sprintf("%s has the receiver *%s, so a plain %s does not have the method, and it is not a Shape. Write the receiver without the star.", m[2], m[1], m[1])
	}
	if receiver, name := t.own.parts(); name != "" && receiver == "" && (strings.Contains(text, name) || strings.Contains(text, "function result")) {
		return fmt.Sprintf("your code compiles, but Check cannot use %s: %s. The first line of the function should be: func %s.", name, text, t.own.decl)
	}
	if m := regexp.MustCompile(`(\w+) does not implement .*wrong type for method (\w+)\), have (.+), want (.+)$`).FindStringSubmatch(text); m != nil {
		return fmt.Sprintf("%s has a method %s, but its first line says %s, and it should say %s. (What the method has to know about its own value is in the receiver.)", m[1], m[2], m[3], m[4])
	}
	wanted := own{decl: t.calls}
	if m := regexp.MustCompile(`type \w+\.(\w+) has no field or method \w+`).FindStringSubmatch(text); m != nil {
		wanted.decl = fmt.Sprintf("(x %s) %s", m[1], t.calls)
	}
	return fmt.Sprintf("your code compiles, but Check cannot use it: %s. Check calls %s. Keep that name and those types, as the starter has them.%s", text, t.calls, c.nearly(wanted))
}

func short(dir, file string) string {
	return strings.TrimPrefix(strings.TrimPrefix(file, "eta/"), dir+"/") // eta: chapter 17 has a module of its own
}

func firstLine(out string) string {
	for _, line := range strings.Split(out, "\n") {
		if line = strings.TrimSpace(line); line != "" && !strings.HasPrefix(line, "#") {
			return line
		}
	}
	return "nothing"
}

// ---------- what go vet says ----------

// A remark is a friendly note. It never fails a task.
type remark struct {
	problem
	note string // written already (then the problem is empty)
}

// vet asks go vet about files or packages that compile.
func vet(dir string, what ...string) []remark {
	p := goTool(dir, append([]string{"vet"}, what...)...)
	out := p.stdout + p.stderr
	var remarks []remark
	for _, found := range parse(out) {
		remarks = append(remarks, remark{problem: found})
	}
	if len(remarks) > 0 {
		say("Remarks from go vet, Go's second reader. They do not fail a task:", out)
	}
	return remarks
}

var (
	directive = regexp.MustCompile(`(\S+) call has possible Printf formatting directive (\S+)`)
	newline   = regexp.MustCompile(`(\S+) arg list ends with redundant newline`)
	wrongVerb = regexp.MustCompile(`(\S+) format (%\S*\w) has arg (.+) of wrong type (\S+)$`)
	noValue   = regexp.MustCompile(`(\S+) format (%\S*\w) reads arg #\d+, but call has \d+ arg`)
	copied    = regexp.MustCompile(`(?:copies lock value|passes lock by value)[^:]*: .*?sync\.(WaitGroup|Mutex|RWMutex)`)
)

// text puts a remark into plain words. harmless says that it can never be the reason why a task fails.
func (r remark) text() (text string, harmless bool) {
	if r.note != "" {
		return r.note, true
	}
	at := fmt.Sprintf("line %d of %s", r.line, filepath.Base(r.file))
	if m := directive.FindStringSubmatch(r.problem.text); m != nil {
		return fmt.Sprintf("One more thing: in %s, %s prints %s just as it is written. Only Printf puts a value in its place.", at, m[1], m[2]), true
	}
	if m := wrongVerb.FindStringSubmatch(r.problem.text); m != nil {
		return fmt.Sprintf("Look at %s: %s does not fit %s, of the type %s. %%d is for whole numbers, %%s for text, %%.2f for a float64, and %%v fits everything.", at, m[2], m[3], m[4]), false
	}
	if m := noValue.FindStringSubmatch(r.problem.text); m != nil {
		return fmt.Sprintf("Look at %s: the text in %s has a %s, and no value comes after the text to fill it.", at, m[1], m[2]), false
	}
	if m := newline.FindStringSubmatch(r.problem.text); m != nil {
		return fmt.Sprintf("One more thing: %s ends the line by itself, so the \\n in %s adds an empty line.", m[1], at), true
	}
	if r.problem.text == "unreachable code" {
		return fmt.Sprintf("One more thing: Go never gets to %s, because of what comes before it (a return, for example). You can delete that line.", at), true
	}
	if strings.HasPrefix(r.problem.text, "WaitGroup.Add called from inside new goroutine") {
		return fmt.Sprintf("One more thing: on %s, Add runs inside the new goroutine. Wait() can be faster, and then it finds nothing to wait for. Call Add before the word go.", at), false
	}
	if m := copied.FindStringSubmatch(r.problem.text); m != nil {
		return fmt.Sprintf("One more thing: on %s, a sync.%s is copied, and a copy counts or locks only for itself. Hand over its address: & in front of it, and *sync.%s as the type.", at, m[1], m[1]), false
	}
	if strings.HasPrefix(r.problem.text, "struct field tag") {
		return fmt.Sprintf("Look at the tag on %s: Go cannot read it, so nobody sees it. A tag looks like `json:\"name\"`, with the name in double quotes and no space after the colon.", at), false
	}
	if strings.HasPrefix(r.problem.text, "call of Unmarshal passes non-pointer") {
		return fmt.Sprintf("On %s, Unmarshal gets a copy of your variable. It needs its address: put & in front.", at), false
	}
	return fmt.Sprintf("One more thing, from go vet, about %s: %s.", at, strings.TrimSuffix(r.problem.text, ".")), false
}

var funcLine = regexp.MustCompile(`^func\s+(?:\([^)]*\)\s*)?(\w+)`)

// owner is the task a remark belongs to: the one whose file or function it is about, else the chapter's last task (a
// function of the learner's own).
func (c chapter) owner(r remark) string {
	last := c.tasks[len(c.tasks)-1].id
	if r.note != "" {
		return last
	}
	for _, t := range c.tasks {
		if t.file != "" && strings.HasSuffix(r.file, t.file) {
			return t.id
		}
	}
	name := enclosing(c.dir, r.problem)
	if name == "" {
		return c.tasks[0].id // above every function: a type or a variable, which the first task works on
	}
	for _, t := range c.tasks {
		if called, _, _ := strings.Cut(t.calls, "("); called != "" && called == name {
			return t.id
		}
	}
	return last
}

// ---------- how a program stopped ----------

const (
	exitTooLong = 97 // kit.ExitTooLong
	exitTooMuch = 98 // kit.ExitTooMuch
)

// A goroutine as Go prints it when a program stops: what it was doing, and the learner's line it was on. outer is the
// learner's line where it all began: the last one of the trace.
type goroutine struct {
	state string
	file  string
	line  int
	outer problem
}

var (
	goroutineLine = regexp.MustCompile(`^goroutine \d+ (?:gp=\S+ m=\S+ (?:mp=\S+ )?)?\[([^\],]+)`)
	frameLine     = regexp.MustCompile(`^\t(\S+\.go):(\d+)`)
	panicLine     = regexp.MustCompile(`(?m)^panic: (.*)$`)
	recovered     = regexp.MustCompile(` \[recovered.*\]$`)
	fatalLine     = regexp.MustCompile(`(?m)^fatal error: (.*)$`)
	stoppedAfter  = regexp.MustCompile(`(?m)^stopped after (\d+) seconds$`) // kit.stop
)

// goroutines reads a trace. For each goroutine it keeps the first and the last line that is in the learner's folder.
func goroutines(dir, trace string) []goroutine {
	var all []goroutine
	for _, line := range strings.Split(trace, "\n") {
		if m := goroutineLine.FindStringSubmatch(line); m != nil {
			all = append(all, goroutine{state: m[1]})
		} else if m := frameLine.FindStringSubmatch(line); m != nil && len(all) > 0 {
			g := &all[len(all)-1]
			if file, mine := strings.CutPrefix(m[1], root+"/"+dir+"/"); mine {
				g.outer.file = file
				g.outer.line, _ = strconv.Atoi(m[2])
				if g.line == 0 {
					g.file, g.line = file, g.outer.line
				}
			}
		}
	}
	return all
}

func (g goroutine) where() string {
	if g.line == 0 {
		return ""
	}
	return fmt.Sprintf(", on line %d of %s", g.line, g.file)
}

// busy says whether a goroutine still works (or sleeps, or prints), and does not wait for another goroutine.
func busy(state string) bool {
	return !strings.HasPrefix(state, "chan ") && !strings.HasPrefix(state, "sync.") && !strings.HasPrefix(state, "select") && !strings.HasPrefix(state, "semacquire")
}

// blamed picks the goroutine to tell the learner about: the one that called their function, unless that one only waits
// for another that is still busy, or that is stuck at a lock or a channel itself.
func blamed(all []goroutine) goroutine {
	var first, stuck goroutine
	for _, g := range all {
		switch {
		case g.line == 0:
		case busy(g.state):
			return g
		case first.line == 0:
			first = g
		case stuck.line == 0 && !strings.Contains(g.state, "WaitGroup"):
			stuck = g
		}
	}
	if strings.Contains(first.state, "WaitGroup") && stuck.line != 0 {
		return stuck
	}
	return first
}

// explainCrash says why a program gave no answer. call is what Check asked, or how the program was started.
func explainCrash(dir, call string, p process) string {
	all := goroutines(dir, p.stderr)
	switch {
	case p.code == exitTooLong:
		g, after := blamed(all), "10"
		if m := stoppedAfter.FindStringSubmatch(p.stderr); m != nil {
			after = m[1]
		}
		if g.line != 0 && !busy(g.state) {
			return fmt.Sprintf("%s was still waiting after %s seconds%s, so Check stopped it. %s", call, after, g.where(), waiting(g.state))
		}
		return fmt.Sprintf("%s was still running after %s seconds%s, so Check stopped it. Look at the loop there: what makes it end?%s", call, after, g.where(), plusBehind(dir, g))
	case p.code == exitTooMuch:
		return fmt.Sprintf("%s had already filled 100 MB of memory%s, so Check stopped it. Something grows there in a loop that does not end.", call, blamed(all).where())
	case p.tooLong:
		return fmt.Sprintf("%s was still running after %d seconds, so Check stopped it. Look for a loop that never ends.", call, int(stopAfter.Seconds()))
	case p.killed:
		return fmt.Sprintf("%s used up all the memory, so the system stopped it. Look for something that grows in a loop that never ends.", call)
	}
	where := ""
	if len(all) > 0 {
		where = all[0].where()
	}
	if m := fatalLine.FindStringSubmatch(p.stderr); m != nil {
		switch {
		case strings.Contains(m[1], "stack overflow"):
			return fmt.Sprintf("%s called itself again and again until there was no room left%s (%s). A function that calls itself needs a case where it stops.", call, where, m[1])
		case strings.Contains(m[1], "concurrent map"):
			advice := "Lock a sync.Mutex before each use of the map and unlock it after, or send the counts over a channel."
			if len(all) > 0 {
				lines := around(dir, problem{file: all[0].file, line: all[0].line})
				if mutexInLoop(lines) {
					advice = "There is a mutex, but it is made inside the loop, so each goroutine has one of its own and waits for nobody. Make one above the loop, and all of them use that one."
				} else if strings.Contains(strings.Join(lines, "\n"), ".RLock()") {
					advice = "RLock lets many in at the same time, because reading harms nobody. For writing it is Lock and Unlock."
				}
			}
			return fmt.Sprintf("%s crashed%s: %s. Several goroutines used one map at the same moment. %s", call, where, m[1], advice)
		}
		return fmt.Sprintf("%s crashed%s: %s.", call, where, m[1])
	}
	if m := panicLine.FindStringSubmatch(p.stderr); m != nil {
		text := recovered.ReplaceAllString(strings.TrimPrefix(m[1], "runtime error: "), "")
		text = strings.TrimSuffix(text, ".")
		why := panicMeaning(text)
		if why == "" && len(all) > 0 {
			at := problem{file: all[0].file, line: all[0].line}
			if packageName(dir, at) != "main" && strings.Contains(sourceLine(dir, at), "panic(") {
				why = "That is your own call of panic, and it ends the whole program. Give an error back with return instead."
			}
		}
		return strings.TrimSpace(fmt.Sprintf("%s stopped with a panic%s: %s. %s", call, where, text, why))
	}
	return fmt.Sprintf("%s ended the whole program (exit code %d) before it gave an answer. os.Exit and log.Fatal do that. Give back a value or an error with return instead.", call, p.code)
}

// Lines that Go runs by itself when a program starts: func init(), and a variable outside of the functions whose value
// comes from a call.
var startLine = regexp.MustCompile(`^(func init\(\)|var\s+\w.*=.*\()`)

var mutexMade = regexp.MustCompile(`\bvar \w+ sync\.(?:RW)?Mutex|:=\s*(?:&|new\()?sync\.(?:RW)?Mutex`)

// mutexInLoop: is a mutex made deeper in the function than its first level? Then every goroutine gets a new one.
func mutexInLoop(function []string) bool {
	depth := 0
	for _, line := range function {
		line = bare(line)
		if depth > 1 && mutexMade.MatchString(line) {
			return true
		}
		depth += strings.Count(line, "{") - strings.Count(line, "}")
	}
	return false
}

// explainStart says why a program stopped before Check had called anything. Then it is no task function that is to
// blame, but a line of the learner's that runs by itself at the start.
func explainStart(dir, name string, p process) string {
	var at problem
	if all := goroutines(dir, p.stderr); len(all) > 0 && all[0].outer.line > 0 {
		at = all[0].outer
	} else {
		files, _ := filepath.Glob(filepath.Join(root, dir, "*.go"))
		for _, path := range files {
			src, _ := os.ReadFile(path)
			for i, line := range strings.Split(string(src), "\n") {
				if at.line == 0 && startLine.MatchString(line) {
					at = problem{file: filepath.Base(path), line: i + 1}
				}
			}
		}
	}
	line := "a line outside of your functions"
	if at.line > 0 {
		line = fmt.Sprintf("line %d of %s", at.line, at.file)
	}
	how := fmt.Sprintf("it ends the program with exit code %d", p.code)
	if m := regexp.MustCompile(`(?m)^(?:panic|fatal error): (.*)$`).FindStringSubmatch(p.stderr); m != nil {
		how = "Go says \"" + strings.TrimPrefix(recovered.ReplaceAllString(m[1], ""), "runtime error: ") + "\""
	} else if p.tooLong {
		how = fmt.Sprintf("it was still busy after %d seconds", int(stopAfter.Seconds()))
	} else if p.killed {
		how = "it used up all the memory"
	}
	return fmt.Sprintf("%s stops everything before Check can call %s: %s. Go runs func init() and variables outside of the functions by itself, at the start. Fix that line or delete it.", line, name, how)
}

func waiting(state string) string {
	switch {
	case strings.Contains(state, "WaitGroup"), strings.Contains(state, "semacquire"):
		return "wg.Wait() goes on only when every goroutine it counts has called wg.Done(). One of them never does."
	case strings.Contains(state, "chan receive"):
		return "It waits for a value from a channel, but no goroutine sends one any more. Count the sends and the receives."
	case strings.Contains(state, "chan send"):
		return "It wants to send on a channel, but nobody takes the value out. Count the sends and the receives."
	case strings.Contains(state, "Mutex"):
		return "It waits at Lock() for an Unlock() that never comes."
	}
	return "Something it waits for never happens."
}

var outOfRange = regexp.MustCompile(`index out of range \[(-?\d+)\](?: with length (\d+))?`)

func panicMeaning(text string) string {
	if m := outOfRange.FindStringSubmatch(text); m != nil {
		switch length, _ := strconv.Atoi(m[2]); {
		case m[2] == "":
			return "Positions start at 0."
		case length == 0:
			return "It is empty, so it has no position at all, not even 0."
		case length == 1:
			return "It has only one item, at position 0."
		default:
			return fmt.Sprintf("With %d items the positions go from 0 to %d.", length, length-1)
		}
	}
	switch {
	case strings.Contains(text, "slice bounds out of range"):
		return "The slice asks for a part that is not there."
	case strings.Contains(text, "nil map"):
		return "Nobody made this map yet. Make it first, with make(map[...]...)."
	case strings.Contains(text, "nil pointer"):
		return "A pointer there is nil: it points to nothing."
	case strings.Contains(text, "divide by zero"):
		return "Look at the number you divide by before you divide."
	case strings.Contains(text, "send on closed channel"):
		return "After close, nothing more can go into a channel. The one who sends closes it, after the last value."
	case strings.Contains(text, "close of closed channel"):
		return "A channel can be closed only once. The one who sends closes it, after the last value."
	case strings.HasPrefix(text, "interface conversion"):
		return "The brackets after the dot name one type, and another one was in there. What the interface promises, you can ask every item for, without naming its type."
	}
	return ""
}
