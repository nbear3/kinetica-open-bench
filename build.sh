#!/bin/sh
# Builds bench.jar: Bench.kt with Kinetica's engine sources (unmodified). KINETICA: a checkout.
K=${KINETICA:-$HOME/src/ext/kinetica}
kotlinc Bench.kt "$K/app/src/main/java/com/kinetica/keyboard/engine" -include-runtime -d bench.jar
