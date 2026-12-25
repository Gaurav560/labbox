#!/usr/bin/env bash
# Hidden checks for Spring Boot. Each chapter's checks are JUnit tests (MockMvc) copied into a temporary
# copy of that chapter's project and run offline with Maven. They print one @@RESULT line per task and
# never fail the build, so every task gets a result. A project that does not compile, or an app that does
# not start, fails only that chapter's tasks. LABBOX_CHAPTER (set by LabBox) limits the run to one chapter.
set -u
W=/check/workspace
T=/check/tests

# chapter id | project folder | tasks
CHAPTERS="
00-what-is-spring-boot|00-what-is-spring-boot|app_name
01-how-the-web-works|01-how-the-web-works|http_status http_methods
02-maven-and-the-project|02-maven-and-the-project|add_actuator project_identity
03-first-endpoints|03-first-endpoints|hello merchants
04-app-startup|04-app-startup|component_scan greeting_property
05-beans|05-beans|price_service one_counter
06-dependency-injection|06-dependency-injection|primary_gateway all_gateways
07-configuration-and-profiles|07-configuration-and-profiles|shop_properties prod_profile
08-auto-configuration|08-auto-configuration|backs_off on_property
09-bean-lifecycle|09-bean-lifecycle|post_construct prototype_scope
10-how-spring-handles-requests|10-how-spring-handles-requests|class_prefix method_routing
11-reading-the-request|11-reading-the-request|product_by_id search_products
12-request-bodies|12-request-bodies|create_product product_view
13-status-codes|13-status-codes|created_201 delete_204
14-layers|14-layers|thin_controller budget_products
15-updating-and-deleting|15-updating-and-deleting|put_product patch_price
16-validation|16-validation|validate_product validate_customer
17-errors|17-errors|not_found_problem validation_problem
18-filters-and-interceptors|18-filters-and-interceptors|request_id_filter handled_by_interceptor
19-database|19-database|product_entity unique_sku
20-repositories|20-repositories|find_by_category sku_conflict
21-relationships|21-relationships|order_items fix_n_plus_one
22-paging|22-paging|paged_products price_range
23-transactions|23-transactions|place_order_atomic rollback_checked
24-migrations|24-migrations|add_category_column set_categories
25-testing-controllers|25-testing-controllers|controller_test catches_bug
26-testing-data|26-testing-data|repository_test catches_query_bug
27-logging-and-health|27-logging-and-health|health_info log_warning
28-security|28-security|public_and_protected admin_only
29-calling-services|29-calling-services|fetch_stock handle_supplier_errors
30-capstone|30-capstone|checkout checkout_errors
"

APP_MARK='^[[:space:]]*@([a-z]+\.)*SpringBootApplication'

# A text for a @@RESULT line: one line, no control characters, quotes and backslashes escaped.
json_text() {
  printf '%s' "$1" | tr '\n\t' '  ' | tr -d '\000-\037' | sed 's/\\/\\\\/g; s/"/\\"/g'
}

fail_all() { # tasks message
  local m; m=$(json_text "$2")
  for t in $1; do echo "@@RESULT {\"task\": \"$t\", \"passed\": false, \"message\": \"Not yet: $m\"}"; done
}

result() { # task passed message
  local m; m=$(json_text "$3")
  echo "@@RESULT {\"task\": \"$1\", \"passed\": $2, \"message\": \"$m\"}"
}

# Why Maven did not get as far as running the tests: pom.xml, a library, or the compiler. Its own words, with the file and
# the line. Prints nothing when the project was built.
build_reason() { # log, the project's folder
  local log=$1 l x line parent="<groupId>org.springframework.boot</groupId>, <artifactId>spring-boot-starter-parent</artifactId> and <version>4.2.1</version>"
  if l=$(grep -m1 "Non-resolvable parent POM" "$log"); then
    x=$(printf '%s' "$l" | sed -nE 's/.* ([^ ]+):pom:([^ ]+) \(absent\).*/\1 \2/p'); line=$(printf '%s' "$l" | grep -oE "line [0-9]+" | tail -1)
    case "$x" in
      "org.springframework.boot:spring-boot-starter-parent "*)
        echo "pom.xml asks for Spring Boot ${x#* }, but this machine has 4.2.1 and works without the internet. In the <parent> of pom.xml, write <version>4.2.1</version>, and <java.version>25</java.version> below it.$(old_names "$2/pom.xml")";;
      *) echo "pom.xml, ${line:-the parent}: Maven cannot find the parent${x:+ ${x% *}}. Nothing of your own belongs inside <parent>. It must stay $parent. Your project's own name goes into the <artifactId> below <groupId>com.shop</groupId>.";;
    esac
  elif l=$(grep -m1 -E "'parent\.[a-zA-Z]+' is missing" "$log"); then
    echo "pom.xml, $(printf '%s' "$l" | grep -oE "line [0-9]+" | head -1): one line of the <parent> is missing. It needs $parent."
  elif grep -q "'dependencies\.dependency\.version' for .* is missing" "$log" && ! grep -q "<parent>" "$2/pom.xml"; then
    echo "pom.xml has no <parent> any more, so nothing chooses the versions of your libraries. Put the block back below <modelVersion>: $parent, all inside <parent>...</parent>."
  elif l=$(grep -m1 -E "'dependencies\.dependency\.version' for .* is missing" "$log"); then
    x=$(printf '%s' "$l" | sed -E "s/.*version' for ([^ ]*) is missing.*/\1/; s/:jar.*//"); line=$(printf '%s' "$l" | grep -oE "line [0-9]+" | head -1)
    case "$x" in
      org.springframework.boot:*) ;;
      null:* | :*) echo "pom.xml, ${line:-one dependency}: the line <groupId> is missing for ${x##*:}. It says which group the library belongs to. For everything that begins with spring-boot, that is org.springframework.boot."; return;;
      *:spring-boot-*) echo "pom.xml, ${line:-one dependency}: ${x##*:} is asked for in the group ${x%%:*}. Its <groupId> is org.springframework.boot, like that of the other starters."; return;;
    esac
    echo "pom.xml, ${line:-one dependency}: Spring Boot knows no library called ${x##*:}, so it cannot choose a version for it. Is the name spelled right?"
  elif l=$(grep -m1 -E "(Non-parseable|Invalid) POM" "$log"); then
    x=$(printf '%s' "$l" | sed -E 's/.*pom\.xml: //; s/ \(position:.*//'); line=$(printf '%s' "$l" | grep -oE "line [0-9]+, column [0-9]+" | tail -1)
    case "$x" in *"Unrecognised tag: 'dependency'"*) x="$x. That means: a <dependency> begins where none may stand. Is it outside <dependencies>, or is the </dependency> of the one above it missing?";; esac
    echo "Maven cannot read pom.xml, ${line:-somewhere}: $x"
  elif l=$(grep -m1 -E "must be unique: .*duplicate declaration" "$log"); then
    x=$(printf '%s' "$l" | sed -E 's/.*must be unique: ([^ ]*) ->.*/\1/; s/:jar.*//'); line=$(printf '%s' "$l" | grep -oE "line [0-9]+" | head -1)
    echo "pom.xml, ${line:-one dependency}: ${x##*:} is there twice. Remove one of the two."
  elif l=$(grep -m1 -oE "release version [0-9]+ not supported" "$log"); then
    echo "pom.xml asks for Java $(printf '%s' "$l" | tr -dc 0-9), and this machine has Java 25. Correct <java.version>."
  elif grep -q "Could not resolve dependencies\|Could not find artifact\|Could not resolve artifact" "$log"; then
    x=$(grep -m1 -E "^\[ERROR\] dependency: " "$log" | sed -E 's/^\[ERROR\] dependency: ([^ ]*).*/\1/')
    echo "pom.xml asks for a library that is not in this machine, which works without the internet: ${x:-see Output}. Check its name, and leave out its <version>: Spring Boot chooses the right one."
  elif l=$(grep -m1 -E "\[ERROR\] .*\.java:\[[0-9]+,[0-9]+\]" "$log"); then
    compile_reason "$log" "$l"
  elif grep -q "COMPILATION ERROR" "$log"; then
    echo "the project does not compile: see Output."
  elif grep -q "\[Help 1\]" "$log" && ! grep -q "maven-surefire-plugin" "$log"; then
    # Anything else that stops Maven before the tests: its first complaint, in its own words.
    x=$(grep -E "^\[(ERROR|FATAL)\]" "$log" | sed -E 's/^(\[(ERROR|FATAL)\] *)+//' | grep -m1 -vE '^$|^Some problems were encountered|^The build could not read|^The project ' | sed -E 's/ -> \[Help [0-9]+\]$//; s/[: ]+$//' | cut -c1-300)
    echo "Maven stopped before your app was built. It says: ${x:-see Output}."
  fi
}

# Spring Boot 4 gave some starters new names: say which old ones this pom.xml still has.
old_names() { # pom.xml
  local old new list=""
  while read -r old new; do
    grep -q "<artifactId>$old</artifactId>" "$1" 2>/dev/null && list="$list${list:+, and }$old is now $new"
  done <<< "spring-boot-starter-web spring-boot-starter-webmvc
spring-boot-starter-test spring-boot-starter-webmvc-test
flyway-core spring-boot-starter-flyway"
  [ -z "$list" ] || echo " New names in Spring Boot 4: $list."
}

# "ProductController.java, line 21: cannot find symbol (class Page)": the compiler's first message, whole.
compile_reason() { # log, the first line with a file name
  local file line text more moved add=""
  file=$(printf '%s' "$2" | sed -E 's/.*\/([^/]*\.java):\[.*/\1/')
  line=$(printf '%s' "$2" | sed -E 's/.*\.java:\[([0-9]+),.*/\1/')
  text=$(printf '%s' "$2" | sed -E 's/.*\.java:\[[0-9]+,[0-9]+\] *//')
  # The lines right below it: which symbol, and where the compiler looked for it.
  more=$(grep -m1 -A2 -F "$2" "$1" | awk 'NR > 1 && /\.java:\[/ {exit} {print}' | sed -n -E 's/^(\[ERROR\])? +(symbol|location): +/\2: /p' | tr '\n' ' ' | sed -E 's/ +/ /g; s/symbol: //; s/ ?location: /, in /; s/ $//')
  if printf '%s' "$2" | grep -q "src/test/java/.*/check/"; then
    file=$(printf '%s' "$2" | sed -E 's/^\[ERROR\] (.*)\/src\/test\/java\/.*/\1/')/pom.xml
    if ! grep -q "<artifactId>spring-boot-starter-webmvc-test</artifactId>" "$file" 2>/dev/null; then
      echo "pom.xml has no spring-boot-starter-webmvc-test (with <scope>test</scope>), and the check needs it. In Spring Boot 4 it takes the place of spring-boot-starter-test."
      return
    fi
    more=${more:-$text}
    echo "the check looked for something that is not in your project: ${more%;}. Did you rename or remove it?"
    return
  fi
  case "$text" in *"cannot be applied to given types"*)
    # A call with the wrong values: what the method takes, and what this line gives it.
    more=$(grep -m1 -A3 -F "$2" "$1" | sed -nE 's/^(\[ERROR\])? +(required|found): +/\2 /p' | sed -E 's/([a-z]+\.)+//g; s/,/, /g; s/^required (.*)/it takes: \1/; s/^found (.*)/; your line gives: \1/' | tr -d '\n')
    text=${text%;}
    # Products had a cost in chapters 13, 16 and 17 until December 2026; a controller from then still passes a 0 for it.
    case "$text $more" in *"ProductRepository "*"it takes: String, int; your line gives: String, int, int") add=" A product has no cost here any more, so take the last value out.";; esac;;
  *"compact source file should not have package declaration"*)
    # A method below the class's last }: Java 25 takes the file for a small program without a class, and names line 1.
    add=$(awk '/^}/ {end = 1; next} end && NF {print NR; exit}' "$(printf '%s' "$2" | sed -E 's/^\[ERROR\] (.*\.java):\[.*/\1/')" 2>/dev/null)
    add=" That means: something stands outside the class${add:+, from line $add on}. Move it inside, above the last } of the class.";;
  *"incompatible types: "*)
    # The compiler names every class with its package, and puts the reason for a bad ?: or lambda into the next line.
    case "$text" in *" expression"|*" method reference") text="$text: $(grep -m1 -A1 -F "$2" "$1" | tail -1 | sed -E 's/^(\[ERROR\])? +//')";; esac
    text=$(printf '%s' "$text" | sed -E 's/\b([a-z][a-z0-9]*\.)+([A-Z])/\2/g; s/capture#[0-9]+ of //g')
    case "$text" in
      *"HeadersBuilder<?> cannot be converted to "*|*"BodyBuilder cannot be converted to "*) add=" That means: the answer is not finished. It needs .build() at the end, or .body(...) with something to send.";;
      *"inference variable T has incompatible bounds"*) add=" That means: this line gives another type than the one that is wanted here. Look at the type in front of the method's name, or of the variable's: is one more call missing at the end of the line?";;
      *"ResponseEntity<T> conforms to "*) add=" That means: this line gives back a ResponseEntity, but the method promises ${text##*conforms to }. The type stands in front of the method's name: ResponseEntity<${text##*conforms to }>.";;
    esac;;
  *"annotation interface not applicable to this kind of declaration"*)
    add=" That means: $(sed -n "${line}p" "$(printf '%s' "$2" | sed -E 's/^\[ERROR\] (.*\.java):\[.*/\1/')" | sed -E 's/^ +//' | cut -c1-80) is not made for what stands right below it. Is it meant for a method or a field further down, or for the class?";;
  *"not a statement"*) add=" That means: Java cannot do anything with what stands there. Is a word missing in front of it, such as return?";;
  *"class, interface, enum, or record expected"*) add=" That means: the class has ended before this line. Look above it for a } too many.";;
  *"reached end of file while parsing"*) add=" That means: a } is missing somewhere above.";;
  esac
  # @Size(40), @Pattern("..."): an annotation without a single value.
  case "$more" in "method value(), in @interface "*) add=" That means: @${more##*.} has no single value. Name what you set: something = ... inside its brackets.";; esac
  moved=$(moved_class "$text")
  [ -n "$moved$add" ] || add=$(missing_import "$2" "$line" "$more")
  echo "the project does not compile. $file, line $line: $text${more:+ ($more)}$moved.${add:-}"
}

# A class used without its import is the most common compile error: name the line that is missing. The project's own
# classes first, then the list of every import in this course.
missing_import() { # the compiler's line, the line number, which symbol
  local path code kind name own import
  path=$(printf '%s' "$1" | sed -E 's/^\[ERROR\] (.*\.java):\[.*/\1/')
  code=$(sed -n "$2p" "$path" 2>/dev/null)
  case "$code" in
    import\ *) kind=import; name=$(printf '%s' "$code" | sed -nE 's/^import .*\.([A-Za-z0-9_]+);.*/\1/p');;
    *) read -r kind name <<< "$(printf '%s' "$3" | sed -nE 's/^(class|variable|method) ([A-Za-z0-9_]+).*/\1 \2/p')"
       # HttpClientErrorException.NotFound without its import: the compiler takes the first name for a package.
       [ -n "$name" ] || { kind=class; name=$(printf '%s' "$1" | sed -nE 's/.*package ([A-Z][A-Za-z0-9_]*)(\..*)? does not exist.*/\1/p'); };;
  esac
  [ -n "$name" ] || return
  own=$(find "${path%%/src/*}/src/main/java" -name "$name.java" 2>/dev/null | head -1)
  if [ -n "$own" ]; then import="import $(package_of "$own").$name;"
  else import=$(sed -n "s/^$name \(import .*\)/\1/p" "$T/common/imports.txt"); fi
  # when(...) and get(...) are methods: they need "import static", and only a test calls them by their bare name.
  case "$kind:$import" in
    *: | variable:"import static "* ) return;;
    method:"import static "*) case "$path $3" in */src/test/java/*", in class "*) ;; *) return;; esac;;
    method:*) return;;
  esac
  grep -qF "$import" "$path" && return
  if [ "$kind" = import ]; then echo " This import should be: $import"
  else echo " One line is missing at the top of $(basename "$path"): $import"; fi
}

# Imports from pages about Spring Boot 3: say where the class lives now.
moved_class() { # the compiler's message
  case "$1" in
    *org.springframework.boot.test.autoconfigure.web.servlet*) echo ". In Spring Boot 4 this package is org.springframework.boot.webmvc.test.autoconfigure";;
    *org.springframework.boot.test.autoconfigure.orm.jpa*) echo ". In Spring Boot 4, DataJpaTest is in org.springframework.boot.data.jpa.test.autoconfigure, and TestEntityManager in org.springframework.boot.jpa.test.autoconfigure";;
    *org.springframework.boot.test.mock.mockito*) echo ". Spring Boot 4 has no @MockBean any more: use @MockitoBean from org.springframework.test.context.bean.override.mockito";;
    *com.fasterxml.jackson.databind*|*com.fasterxml.jackson.core*) echo ". Spring Boot 4 comes with Jackson 3: its package is tools.jackson";;
  esac
}

# Why the app did not start: Spring's own description when it wrote one, or else the deepest "Caused by" (the real
# reason). Both can go on over several lines. When the learner's own code threw it: which exception, which file and line.
start_reason() { # log, package of the project, the project's src/main/java
  local why at apps
  apps=$(grep -rlE --include=*.java "$APP_MARK" "$3" 2>/dev/null | sed 's/.*\///' | sort)
  if [ "$(printf '%s\n' "$apps" | grep -c .)" -gt 1 ]; then
    echo "$(printf '%s' "$apps" | tr '\n' '#' | sed 's/#/ and /g') are both marked @SpringBootApplication. An app has one such class; take the mark off the other one"
    return
  fi
  why=$(awk '/^Description:/ {d = 1; next} /^Action:/ {if (d) exit} d && NF {print}' "$1" | tr '\n' ' ')
  if [ -z "$why" ]; then
    why=$(awk '
      /^Caused by: / {text = $0; more = 6; next}
      /^\t(at |\.\.\.)/ || !NF || /^[0-9][0-9][0-9][0-9]-/ || /^\[/ {more = 0}
      more-- > 0 {text = text " " $0}
      END {print text}' "$1")
    at=$(awk -v own="$2." '/^Caused by: /{at = ""} /^\tat / && !at {x = $2; if (index(x, own) == 1 && index(x, own "check.") != 1) at = x; else if (x !~ /^java\./) at = "-"} END {print at}' "$1" | sed -n -E 's/.*\(([^:]*\.java):([0-9]+)\).*/\1, line \2/p')
    if [ -n "$at" ]; then why=$(printf '%s' "$why" | sed -E 's/^Caused by: ([A-Za-z0-9_]+\.)*//; s/\$/./g')" ($at)"
    else why=$(printf '%s' "$why" | sed -E 's/^Caused by: [A-Za-z0-9_.$]+: //; s/^Caused by: //'); fi
  fi
  [ -n "$why" ] || why=$(grep -m1 -E "^([a-z]+\.)+[A-Za-z0-9_$]+(Exception|Error): " "$1" | sed -E 's/^[A-Za-z0-9_.$]+: //')
  # Older tutorials let the advice extend ResponseEntityExceptionHandler, which brings a handler for the same exception.
  case "$why" in *"Ambiguous @ExceptionHandler method mapped"*)
    grep -rq "extends ResponseEntityExceptionHandler" "$3" 2>/dev/null && why="two methods want to handle the same exception, yours and one that comes with ResponseEntityExceptionHandler. Take \"extends ResponseEntityExceptionHandler\" out, or override its method in place of writing one of your own";; esac
  # A bean that is missing: a class of the learner's own without its mark?
  at=$(printf '%s' "$why" | sed -nE "s/.*(required a bean|[Nn]o qualifying bean) of type '([A-Za-z0-9_]+\.)*([A-Za-z0-9_]+)' (that could not be found|available).*/\3/p")
  if [ -n "$at" ]; then
    at=$(find "$3" -name "$at.java" 2>/dev/null | head -1)
    if [ -n "$at" ] && grep -qE "^(public |final |abstract )*class " "$at" && ! grep -qE '^[[:space:]]*@([a-z]+\.)*(Component|Service|Repository|Controller|RestController|Configuration|ConfigurationProperties)\b' "$at"; then
      why="$(printf '%s' "$why" | sed -E 's/[ .]+$//'). Spring makes beans only of classes with a mark, such as @Component or @Service, and $(basename "$at" .java) has none"
    fi
  fi
  # A comment behind a value is part of the value: the app then stops with a message that does not say so.
  at=$(cd "$3/../resources" 2>/dev/null && grep -nE '^[^#!]*[=:].*[^[:space:]][[:space:]]+# ' ./*.properties /dev/null | head -1 | sed -E 's/^\.\/([^:]*):([0-9]+):.*/\1, line \2/')
  [ -n "$at" ] && at="${why:+. }(Look at $at: in this file a comment needs a line of its own. Behind a value it becomes part of the value)"
  printf '%s%s' "$(printf '%s' "$why" | tr '\n\t' '  ' | sed -E 's/  +/ /g; s/[ .;:]+$//' | cut -c1-420)" "$at"
}

# The sentence for a run without results. A log without a reason still gets a sentence that helps.
not_started() { # how the sentence begins, then the same as start_reason
  local why; why=$(start_reason "$2" "$3" "$4")
  echo "$1: ${why:-the log gives no reason. Build and start it in the terminal, read what it prints, then press Check again}."
}

# "tests failures" summed over the surefire reports of one Maven run.
counts() {
  local t=0 f=0 x a n
  for x in "$1"/target/surefire-reports/TEST-*.xml; do
    [ -f "$x" ] || continue
    a=$(grep -m1 -o '<testsuite [^>]*' "$x")
    for k in tests failures errors; do
      n=$(printf '%s' "$a" | sed -n "s/.* $k=\"\([0-9]*\)\".*/\1/p"); n=${n:-0}
      if [ "$k" = tests ]; then t=$((t + n)); else f=$((f + n)); fi
    done
  done
  echo "$t $f"
}

# Chapters whose task is to write tests (they have a tests/<chapter>/own.env). The learner's own tests run on the code the
# chapter came with, and must pass. Then they run again on each planted bug, and must fail there: BUGS in own.env says
# which folder with a broken class belongs to which task. The planted runs go side by side, each in its own copy.
own_run() { # project log
  rm -rf "$1/target/surefire-reports"
  (cd "$1" && MAVEN_OPTS="-Xmx256m" mvn -o -q -B test -DargLine="-Xmx384m" -Dspring.main.banner-mode=off > "$2" 2>&1)
}

# The package of a java file, and the place in src/main/java where a planted class belongs.
package_of() { sed -n 's/^package \([a-zA-Z0-9_.]*\);.*/\1/p' "$1" | head -1; }
place_of() { echo "src/main/java/$(package_of "$1" | tr . /)/$(basename "$1")"; }

# The first test that failed, in surefire's own words: "ProductControllerTest.returnsTheProduct, line 30: Status expected:..."
first_failure() { # log
  local text word full
  text=$(awk '/^\[ERROR\] (Failures|Errors): *$/ {on = 1; next}
    on && /^\[ERROR\]   / {if (got) exit; got = 1; sub(/^\[ERROR\]   /, ""); print; next}
    on && got && /^\[(ERROR|INFO)\]/ {exit}
    on && got && NF {print}' "$1" | tr '\n' ' ' | sed -E 's/  +/ /g; s/ +$//')
  # Surefire writes "NullPointer Cannot invoke ..." for a NullPointerException: give the exception its full name.
  word=$(printf '%s' "$text" | sed -nE 's/^[A-Za-z0-9_$.]+:[0-9]+[^ ]* +([A-Z][A-Za-z]+) .*/\1/p')
  [ -n "$word" ] && full=$(grep -m1 -oE "^([a-z0-9]+\.)+$word(Exception|Error): " "$1")
  [ -n "${full:-}" ] && text=$(printf '%s' "$text" | sed -E "s/^([A-Za-z0-9_$.]+:[0-9]+[^ ]*) +$word /\1 ${full##*.}/")
  printf '%s' "$text" | sed -E 's/^([A-Za-z0-9_$.]+):([0-9]+)[^ ]* +/\1, line \2: /' | cut -c1-420
}

own_tests() { # chapter work tasks
  local chapter=$1 work=$2 tasks=$3 log=/tmp/check/$1.log n bad mine why left f b t copy v pkg
  local MIN_TESTS BUGS MISSING_BEAN="" NULL_FIELD="" MISS_ALL="" SKIP="" elsewhere="" idle none=1
  # shellcheck disable=SC1090
  . "$T/$chapter/own.env"
  if [ -n "$SKIP" ]; then
    grep -rqE "^ *@Test" "$work/src/test/java" --include="$SKIP" 2>/dev/null && elsewhere=" ($SKIP is not looked at here.)"
    find "$work/src/test/java" -name "$SKIP" -type f -delete 2>/dev/null
  fi
  own_run "$work" "$log"
  why=$(build_reason "$log" "$work")
  if [ -n "$why" ]; then fail_all "$tasks" "$why"; tail -25 "$log"; return; fi
  read -r n bad <<< "$(counts "$work")"
  if [ "$n" -lt "$MIN_TESTS" ]; then
    left=$(grep -m1 -oE "@Test method '.*' must not .*It will not be executed\." "$log")
    [ "$n" = 1 ] && v="1 test" || v="$n tests"
    fail_all "$tasks" "found $v in src/test/java, and at least $MIN_TESTS must be there. Maven runs the methods marked @Test in classes whose name ends with Test.$elsewhere${left:+ JUnit says: $left}"; return
  fi
  idle=$(cat "$work"/target/surefire-reports/TEST-*.xml 2>/dev/null | grep -o '<testsuite [^>]*' | sed -n 's/.* skipped="\([0-9]*\)".*/\1/p' | paste -sd+ | sed 's/^$/0/')
  if [ "$((n - ${idle:-0}))" -lt "$MIN_TESTS" ]; then
    [ "$n" = 1 ] && v="your test" || v="$((idle)) of your $n tests"
    fail_all "$tasks" "$v did not run: JUnit skips a test that is marked @Disabled. Take that mark off."; return
  fi
  if [ "$bad" -gt 0 ]; then
    if grep -q "Failed to load ApplicationContext" "$log"; then
      for f in "$T/$chapter/given"/*.java; do pkg=$(package_of "$f"); done
      why=$(not_started "your tests cannot start" "$log" "$pkg" "$work/src/main/java")
      case "$why" in *"that could not be found"*) why="$why $MISSING_BEAN";; esac
    else
      [ "$n" = 1 ] && v="your test fails" || v="$bad of your $n tests fail"
      [ "$n" -gt 1 ] && [ "$bad" = 1 ] && v="${v}s"
      why="$v on the code as it is now, and a test must pass when the code is right. First: $(first_failure "$log")"
      case "$why" in *NullPointerException*'because "this.'*'is null'*) why="$why. $NULL_FIELD";; esac
      # Changed the class under test to see a test fail, and forgot to change it back? Then the test is right: say that first.
      for f in "$T/$chapter/given"/*.java; do
        diff -qwB "$f" "$work/$(place_of "$f")" > /dev/null 2>&1 || why="your $(basename "$f") is not the one this chapter came with. Did you change it to try something? Then change it back, and press Check again. (With your change, $v: $(first_failure "$log"))"
      done
    fi
    fail_all "$tasks" "$why"; tail -40 "$log"; return
  fi
  mine=$n
  for b in $BUGS; do
    [ "$(jobs -rp | wc -l)" -lt 3 ] || wait # three side by side: more would not fit into the memory
    copy=/tmp/check/$chapter-${b#*:}
    rm -rf "$copy"; cp -r "$work" "$copy"; rm -rf "$copy/target"
    for f in "$T/$chapter/${b#*:}"/*.java; do cp "$f" "$copy/$(place_of "$f")"; done
    own_run "$copy" "$copy.log" &
  done
  wait
  [ "$mine" = 1 ] && v="1 test" || v="$mine tests"
  # Tests that pass on every planted bug do not look at the result at all: one sentence says so, for each task.
  for b in $BUGS; do
    copy=/tmp/check/$chapter-${b#*:}
    read -r n bad <<< "$(counts "$copy")"
    { [ "$n" != 0 ] && [ "$bad" = 0 ]; } || none=0
  done
  if [ "$none" = 1 ] && [ -n "$MISS_ALL" ]; then fail_all "$tasks" "$MISS_ALL"; return; fi
  for t in $tasks; do
    why=""
    for b in $BUGS; do
      [ "${b%%:*}" = "$t" ] || continue
      copy=/tmp/check/$chapter-${b#*:}
      why=$(build_reason "$copy.log" "$copy")
      if [ -n "$why" ]; then
        why="the check put its own $(basename "$T/$chapter/${b#*:}"/*.java) into your project, and then it did not compile. ${why#the project does not compile. }"; tail -25 "$copy.log"; break
      fi
      read -r n bad <<< "$(counts "$copy")"
      if [ "$bad" = 0 ]; then left=MISS_${b#*:}; left=${left//-/_}; why=${!left}; break; fi
    done
    left=PASS_$t
    if [ -n "$why" ]; then result "$t" false "Not yet: $why"; else result "$t" true "$v. ${!left}"; fi
  done
}

echo "$CHAPTERS" | while IFS='|' read -r chapter dir tasks; do
  [ -z "$chapter" ] && continue
  [ -n "${LABBOX_CHAPTER:-}" ] && [ "$LABBOX_CHAPTER" != "$chapter" ] && continue
  if [ ! -f "$W/$dir/pom.xml" ]; then fail_all "$tasks" "the project folder $dir is missing from your workspace."; continue; fi
  work=/tmp/check/$chapter
  rm -rf "$work"; mkdir -p "$work"
  (cd "$W/$dir" && tar --exclude=./target --exclude='./[0-9][0-9]-*' -cf - .) | (cd "$work" && tar -xf -)
  if [ -f "$T/$chapter/own.env" ]; then own_tests "$chapter" "$work" "$tasks"; continue; fi
  # The checks go into the package of the learner's @SpringBootApplication class, so Spring finds it.
  # Should there be two, take the one nearest to the top: a second one is somebody's try-out (see start_reason).
  main=$(grep -rlE --include=*.java "$APP_MARK" "$work/src/main/java" 2>/dev/null | awk '{print length($0) "\t" $0}' | sort -n | head -1 | cut -f2-)
  if [ -z "$main" ]; then fail_all "$tasks" "no class with @SpringBootApplication was found in $dir/src/main/java."; continue; fi
  pkg=$(sed -n 's/^package \([a-zA-Z0-9_.]*\);.*/\1/p' "$main" | head -1)
  dest="$work/src/test/java/$(echo "$pkg" | tr . /)/check"
  mkdir -p "$dest"
  # Files that a check brings for its run, at their place in the project (chapter 9: another prices.csv).
  [ -d "$T/$chapter/project" ] && cp -r "$T/$chapter/project/." "$work/"
  # Or a small change to the copy of the learner's project (chapter 3: one more merchant in the list).
  [ -f "$T/$chapter/prepare.sh" ] && bash "$T/$chapter/prepare.sh" "$work"
  for f in "$T/common"/*.java "$T/$chapter"/*.java; do
    sed "s/^package com\.shop\.check;/package $pkg.check;/" "$f" > "$dest/$(basename "$f")"
  done
  log=/tmp/check/$chapter.log
  (cd "$work" && MAVEN_OPTS="-Xmx256m" mvn -o -q -B test -Dsurefire.failIfNoSpecifiedTests=false \
      -Dtest="**/check/*Check" -DargLine='-Xmx384m "-Dcheck.jar=${project.build.finalName}.jar"' -Dspring.main.banner-mode=off > "$log" 2>&1)
  results=$(grep -o '@@RESULT .*' "$log")
  printf '%s\n' "$results" | grep -v '^$'
  missing=""
  for t in $tasks; do printf '%s' "$results" | grep -q "\"task\": \"$t\"" || missing="$missing $t"; done
  if [ -n "$missing" ]; then
    why=$(build_reason "$log" "$work")
    if [ -n "$why" ]; then fail_all "$missing" "$why"
    elif grep -q "forked VM terminated" "$log"; then fail_all "$missing" "your program ended itself while the check was running (for example with System.exit), so the check could not finish."
    else
      # A chapter can know a mistake better than the log does: tests/<chapter>/explain.sh prints what is wrong, or nothing.
      why=""; [ -f "$T/$chapter/explain.sh" ] && why=$(bash "$T/$chapter/explain.sh" "$work" "$log")
      [ -n "$why" ] || why=$(not_started "the app did not start in the check" "$log" "$pkg" "$work/src/main/java")
      fail_all "$missing" "$why"
    fi
    echo "---- $chapter: the last lines of the build ----"; tail -25 "$log"
  fi
done
