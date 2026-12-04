import RevsCore
let args = CommandLine.arguments
if args.count >= 3 && args[1] == "--trace" {
    Trace.run(args[2], args.count >= 4 ? UInt64(args[3])! : 3600)
} else {
    print("Revs")
}
