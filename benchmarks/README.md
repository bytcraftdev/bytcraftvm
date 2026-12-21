# Benchmarks

No measurements have been collected yet. Do not interpret the absence of data as a performance claim.

After a successful proof-enabled build, from the repository root:

```sh
python3 -m benchmarks.run build/bytcraftvm --runs 30 --fuel 100000
python3 -m benchmarks.run build/bytcraftvm --runs 30 --fuel 1000000
```

The workload is a single backwards jump; the harness validates the actual result and exact charged count for every run. It measures process startup, stdin/stdout transport, validation, dispatch and exit together. Three warmups are excluded. Report median, min and max, CPU model, OS, upstream Rattle revision, build rule and fuel. Do not compare this number to an in-process VM throughput result.

To isolate interpreter cost, compare multiple fuel values on the same machine and binary; process overhead remains in the samples. Gas units are not time units.
