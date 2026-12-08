#!/usr/bin/env bash
set -eu
base="$PWD/flakebench-validation/pilot"
export JAVA_HOME=/usr/lib/jvm/java-8-openjdk-amd64
export PATH="$JAVA_HOME/bin:$PATH"
case "$1" in
  marine)
    out="$base/marine/confirmation"
    mkdir -p "$out"
    victim=net.sf.marineapi.ais.event.AbstractAISMessageListenerTest.testSequenceListenerWithIncorrectOrder
    polluter=net.sf.marineapi.nmea.parser.SentenceFactoryTest.testRegisterParserWithAlternativeBeginChar
    printf '%s\n' "$victim" > "$out/pass.order"
    printf '%s\n' "$polluter" "$victim" > "$out/fail.order"
    cd "$base/marine/checkout"
    for i in 1 2 3; do
      for outcome in pass fail; do
        /usr/bin/time -v -o "$out/$outcome-$i.time" timeout -k 10s 120s mvn -B \
          edu.illinois.cs:idflakies-maven-plugin:2.0.0:replay \
          "-Dreplay.path=$out/$outcome.order" "-Dreplay.output_path=$out/$outcome-$i.json" \
          > "$out/$outcome-$i.log" 2>&1
      done
    done
    ;;
  mapper)
    out="$base/mapper-core/confirmation"
    mkdir -p "$out"
    cd "$base/mapper-core/checkout/core"
    for i in 1 2 3; do
      rc=0
      /usr/bin/time -v -o "$out/isolated-$i.time" timeout -k 10s 120s mvn -B \
        edu.illinois:nondex-maven-plugin:2.2.1:nondex \
        '-Dtest=IdTest#testCompositeKeys' -DnondexMode=ONE -DnondexSeed=20344096 \
        -DnondexRuns=1 "-DnondexDir=$out/isolated-$i" > "$out/isolated-$i.log" 2>&1 || rc=$?
      printf '%s\n' "$rc" > "$out/isolated-$i.exit"
    done
    ;;
esac
