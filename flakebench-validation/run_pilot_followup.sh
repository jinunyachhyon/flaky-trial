set -u
base="$PWD/flakebench-validation"
mkdir -p "$base/pilot"/{marine-retry,mapper-core}
stage() {
  name=$1; shift
  if [ -f "$name.exit" ] && [ "$(cat "$name.exit")" = 0 ]; then return 0; fi
  if [ -e "$name.log" ]; then name="$name.$(date +%s)"; fi
  printf '%q ' "$@" > "$name.command"
  printf '\n' >> "$name.command"
  /usr/bin/time -v -o "$name.time" timeout -k 15s 900s "$@" > "$name.log" 2>&1
  rc=$?
  printf '%s\n' "$rc" > "$name.exit"
  return "$rc"
}
run() (
  cd "$base/pilot/$1" || exit
  sha=$2
  module=$5
  export JAVA_HOME=/usr/lib/jvm/java-$3-openjdk-amd64
  export PATH="$JAVA_HOME/bin:$PATH"
  stage setup bash -c 'if [ ! -d checkout/.git ]; then git init checkout || exit; fi; git -C checkout fetch --depth=1 "$1" "$2" && git -C checkout checkout --detach "$2" && git -C checkout rev-parse HEAD' _ "$4" "$sha" || exit
  test "$(git -C checkout rev-parse HEAD)" = "$sha" || exit
  stage environment mvn -v
  du -sk checkout > disk-before.txt
  mvnargs=(mvn -B -f "checkout/$module/pom.xml")
  stage compile "${mvnargs[@]}" -DskipTests test-compile || exit
  stage baseline "${mvnargs[@]}" test
  [ -d checkout/$module/target/test-classes ] || exit
  stage idflakies "${mvnargs[@]}" edu.illinois.cs:idflakies-maven-plugin:2.0.0:detect -Ddetector.detector_type=random-class-method -Ddt.randomize.rounds=20 -Ddt.seed=42 -Ddt.detector.original_order.all_must_pass=false
  stage nondex "${mvnargs[@]}" edu.illinois:nondex-maven-plugin:2.2.1:nondex -DnondexRuns=10 -DnondexSeed=20261208 -DnondexMode=ONE
  du -sk checkout > disk-after.txt
)
case "$1" in
 marine) run marine-retry af0003847db9ba822f67d4f1dceb8de3fe63250a 8 "$PWD/projects/marine-api" . ;;
 mapper) run mapper-core 1764748eedb2f320a0d1c43cb4f928c4ccb1f2f5 8 "$base/pilot/mapper/checkout" core ;;
esac
