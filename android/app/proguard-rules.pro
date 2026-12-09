# What the release build's shrinker (R8) must not touch. The libraries bring their own rules.

# Class and method names stay as written, so crash reports can be read.
-dontobfuscate

# Python reaches classes here by name, through Chaquopy's jclass() (AnkiDroid, Secrets),
# which the shrinker cannot see.
-keep class com.dutrairs.zettelapp.core.** { *; }
